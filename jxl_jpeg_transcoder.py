#!/usr/bin/env python3
"""
jxl_jpeg_transcoder.py — Unified JPEG XL toolkit (Round-trip optimized)

Auto-detect workflow:
  JPEG input -> transcode (lossless encode to JXL)
  JXL input  -> checks for jbrd box -> transcode decode (lossless recovery) if present
               otherwise convert (lossy to JPEG/PNG)
  PNG input  -> convert (to JXL, lossy or modular lossless)

Usage:
  python jxl_jpeg_transcoder.py photo.jpg                    # auto: transcode encode
  python jxl_jpeg_transcoder.py photo.jxl                  # auto: transcode decode (if brob present)
  python jxl_jpeg_transcoder.py photo.jxl --format png     # auto: convert to PNG (if no brob)
  python jxl_jpeg_transcoder.py --help

Requirements:
  cjxl / djxl -> https://github.com/libjxl/libjxl/releases
  exiftool    -> https://exiftool.org
  magick      -> https://imagemagick.org (optional, for ICC)
"""

import subprocess
import atexit
import errno
import os
import sys
import shutil
import base64
import html
import logging
import tempfile
import threading
import hashlib
import io
import math
import argparse
import contextlib
import json
import re
import struct
import uuid
import zlib
from pathlib import Path
from stat import S_ISLNK, S_ISREG, S_IWRITE
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import time
from typing import Optional

# Who wrote a file: recorded in every output's xmpMM:History and printed by
# --version. NOT a user setting. Bumped in ALL FIVE scripts on every release,
# even when only one script changed — tests/test_toolkit_version.py pins the
# five to each other and to the newest section of docs/version_history.md.
TOOLKIT_NAME = "jxl-photo"
TOOLKIT_VERSION = "3.0.0-beta2"
TOOLKIT_URL = "https://github.com/rsilvabr/jxl-photo"


def _import_common():
    """jxl_photo_common.py from THIS script's folder, never another copy found
    on sys.path (a test or a pre-fix proof loads a script from another folder;
    the exe also carries a frozen copy). Refused when its version differs."""
    import importlib.util
    here = Path(__file__).resolve().parent
    for key in ("jxl_photo_common", f"jxl_photo_common@{here}"):
        mod = sys.modules.get(key)
        where = getattr(mod, "__file__", None)
        if where and Path(where).resolve().parent == here:
            break
    else:
        path = here / "jxl_photo_common.py"
        if not path.is_file():
            raise ImportError(f"jxl_photo_common.py is missing next to {Path(__file__).name}: "
                              "copy every file of the release into the same folder")
        key = ("jxl_photo_common" if "jxl_photo_common" not in sys.modules
               else f"jxl_photo_common@{here}")
        spec = importlib.util.spec_from_file_location(key, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[key] = mod
        try:
            spec.loader.exec_module(mod)
        except BaseException:
            sys.modules.pop(key, None)
            raise
    if getattr(mod, "TOOLKIT_VERSION", None) != TOOLKIT_VERSION:
        raise ImportError(f"jxl_photo_common.py is version {getattr(mod, 'TOOLKIT_VERSION', None)} "
                          f"and {Path(__file__).name} is {TOOLKIT_VERSION}: copy every file of the "
                          "release together")
    return mod


# The helpers the scripts share live in jxl_photo_common.py, next to this file
# (AGENTS.md, "The common module"). _G is this script's namespace, which the
# shared helpers that read a setting, the logger or the run state are given.
try:
    _common = _import_common()
except ImportError as _e:
    if __name__ != "__main__":
        raise      # imported by the wrapper or a test: theirs to handle
    sys.exit(f"{Path(__file__).name}: {_e}")
_G = _common.Script(globals())

# Where a provenance refusal sends the user (docs/behavior_and_limitations.md).
GUARD_DOC_URL = (f"{TOOLKIT_URL}/blob/main/docs/behavior_and_limitations.md"
                 f"#renamed-folders-and-the-overwrite-guard")

_HISTORY_MIME = _common._HISTORY_MIME


# Moved to the common module in round 114 (its JPEG check reads it too).
_jpeg_main_eoi_end = _common._jpeg_main_eoi_end
_jpeg_main_eoi = _common._jpeg_main_eoi
_JPEG_SOF_MARKERS = _common._JPEG_SOF_MARKERS
_irb_resources = _common._irb_resources


def _verify_file_integrity(file_path: Path) -> bool:
    """Verify output file integrity before deleting source.

    Branch selection is by content signature where one is unambiguous
    (beside-final temps end in ".tmp" since the item-26 fix — a truncated
    temp is exactly what this check exists to catch), falling back to the
    extension for the rest (a bare ".tmp" of unknown kind refuses — no
    false pass for garbage):
    - JXL: Valid JXL signature + well-formed box chain ending at EOF
    - JPEG: Valid SOI + the EOI that closes the MAIN image, found by walking
      the segment chain (an EXIF thumbnail's EOI does not count;
      trailer-after-EOI is OK)
    - PNG: Valid PNG signature + every chunk's CRC-32 + the image data
      inflated whole (round 114, _png_structure_problem)
    - TIFF: Valid TIFF header + readable last pixel
    """
    if not file_path.exists():
        return False
    
    try:
        stat = file_path.stat()
        if stat.st_size == 0:
            return False

        ext = file_path.suffix.lower()

        # Read the header once; the JXL box walk below reuses the same handle.
        with open(file_path, 'rb') as f:
            header = f.read(12)

        if len(header) < 2:
            return False

        # Beside-final temps end in ".tmp" (item 26), but this check must
        # still verify them — a truncated temp is exactly what it exists to
        # catch. So the branch is chosen by CONTENT where a signature is
        # unambiguous, and falls back to the extension for everything else
        # (TIFF, or a bare ".tmp" of unknown kind, which then refuses — no
        # false pass for garbage).
        _is_jxl = header == b'\x00\x00\x00\x0cJXL \r\n\x87\n'
        _is_jpeg = header[0:2] == b'\xff\xd8' or ext in ('.jpg', '.jpeg', '.jfif', '.jpe')
        _is_png = header[0:8] == b'\x89PNG\r\n\x1a\n' or ext == '.png'
        _is_tiff = (ext in ('.tif', '.tiff')
                    and not (_is_jxl or _is_jpeg or _is_png))

        if _is_jxl:
            # Bare JXL: 0xFF 0x0A. Every output this toolkit produces is a
            # CONTAINER (metadata boxes are always injected), so a bare
            # codestream here means a broken mid-write — and bare files get no
            # structural validation (a 2-byte stub would pass). Refuse.
            if header[0:2] == b'\xff\x0a':
                return False
            if header != b'\x00\x00\x00\x0cJXL \r\n\x87\n':
                return False
            # Walk the box chain: every box must be well-formed and the chain
            # must end exactly at EOF. A codestream box (jxlc/jxlp) must be
            # present — a metadata-only file must never pass the delete gate.
            # A codestream split into jxlp boxes must be WHOLE: indices count
            # up from 0 and the last box has the high bit set (ISO/IEC
            # 18181-2) — a file cut at a box boundary only fails this check.
            # Same rule as the encoder/recompressor _verify_jxl_integrity.
            file_size = stat.st_size
            i = 12
            has_codestream = False
            has_jxlc = False
            jxlp_next = 0
            jxlp_ended = False
            # Box walk re-opens the file only on the delete-gate path (JXL).
            with open(file_path, 'rb') as f:
                while i < file_size:
                    if i + 8 > file_size:
                        return False
                    f.seek(i)
                    box_header = f.read(8)
                    size = int.from_bytes(box_header[0:4], "big")
                    box_type = box_header[4:8]
                    if box_type in (b"jxlc", b"jxlp"):
                        has_codestream = True
                    head = 8
                    if size == 1:
                        if i + 16 > file_size:
                            return False
                        size = int.from_bytes(f.read(8), "big")
                        if size < 16:
                            return False
                        head = 16
                    elif size != 0 and size < 8:
                        return False
                    if size != 0 and i + size > file_size:
                        return False
                    if box_type == b"jxlc":
                        has_jxlc = True
                    elif box_type == b"jxlp":
                        end = file_size if size == 0 else i + size
                        if jxlp_ended or end - (i + head) < 4:
                            return False
                        f.seek(i + head)
                        index = int.from_bytes(f.read(4), "big")
                        if (index & 0x7FFFFFFF) != jxlp_next:
                            return False
                        jxlp_next += 1
                        jxlp_ended = bool(index & 0x80000000)
                    if size == 0:
                        i = file_size
                        break
                    i += size
            if jxlp_next and (has_jxlc or not jxlp_ended):
                return False
            return has_codestream and i == file_size
        
        elif _is_jpeg:
            # SOI at the start AND an EOI (0xFFD9) at the LOGICAL end of the
            # JPEG — a truncated or short-written JPEG must never pass the
            # delete gate. The EOI does NOT have to be the last two bytes:
            # jbrd bit-exact reconstruction preserves trailing data after the
            # EOI (Motion Photos, appended thumbnails, scanner payloads), so
            # the scan walks BACKWARD from EOF until it finds one. The old
            # fixed 64 KiB tail window rejected exactly the files the comment
            # above names — a 200 KB Motion Photo trailer pushed the EOI out
            # of the window, the encode and its bit-exact reconstruction were
            # perfect, yet this check refused both the JPEG and the recovered
            # copy of it (2026-09-21 audit, item 2). Trailer-after-EOI is
            # legitimate; no EOI anywhere is not.
            #
            # "An EOI anywhere" was not enough, though (T2 of the 2026-10-08
            # audit): the EXIF thumbnail inside APP1 is a whole JPEG with its
            # own EOI near the START of the file, so a real camera JPEG cut in
            # half still passed. The EOI must be the one that closes the MAIN
            # image: _jpeg_main_eoi walks the segment chain from the SOI
            # (APPn and friends skipped by their length, entropy-coded data
            # scanned for its terminating marker).
            if header[0:2] != b'\xff\xd8':
                return False
            return _jpeg_main_eoi(file_path)

        elif _is_png:
            # Round 114 (U-06): every chunk's CRC-32 and the image data
            # inflated whole to the bytes IHDR asks for (_png_structure_problem,
            # Python, no libpng). "IEND somewhere in the last 64 KB" passed a
            # PNG with a bit flipped in its IDAT, one with half its IDATs gone
            # and one cut at 60 % with its tail pasted back.
            if header[0:8] != b'\x89PNG\r\n\x1a\n':
                return False
            return _png_structure_problem(file_path) is None

        elif _is_tiff:
            # TIFF: signature, then force a real read of the last page's last
            # pixel — tifffile is lazy and a truncated file can pass a
            # header-only check.
            # Classic (42) or BigTIFF (43), in the byte order the first two
            # bytes name (#585).
            if (header[0:2], header[2:4]) not in {
                    (b"II", b"\x2a\x00"), (b"II", b"\x2b\x00"),
                    (b"MM", b"\x00\x2a"), (b"MM", b"\x00\x2b")}:
                return False
            # Round 113: every strip inside the file, every Deflate strip
            # inflated whole, the chain of pages read to its end — by a
            # reader that is not tifffile (it pads what is missing).
            try:
                if _tiff_structure_problem(file_path) is not None:
                    return False
                import tifffile
                with tifffile.TiffFile(str(file_path)) as tif:
                    if len(tif.pages) == 0:
                        return False
                    last = tif.pages[-1].asarray()
                    _ = last.flat[-1]
                return True
            except Exception:
                return False
        
        # Unknown extension — refuse deletion. The old "conservative allow"
        # was inverted: an unverifiable output must keep its source.
        return False
        
    except (OSError, IOError):
        return False


_tiff_structure_problem = _common._tiff_structure_problem   # round 113
# Round 114 (U-02, U-03, U-06): a JPEG or PNG proven whole by a reader that is
# not the encoder's (see the common module).
_png_structure_problem = _common._png_structure_problem
_codec_damage_warning = _common._codec_damage_warning
_png_head_chunks = _common._png_head_chunks
_JPEG_UNPROVEN = _common._JPEG_UNPROVEN
_jpeg_frame = _common._jpeg_frame
_orient_upright = _common._orient_upright
_canon_pixels = _common._canon_pixels
_pam_array = _common._pam_array
_pixel_stats = _common._pixel_stats


def _jpeg_structure_problem(*a, **k): return _common._jpeg_structure_problem(_G, *a, **k)


def _image_damage(*a, **k): return _common._image_damage(_G, *a, **k)


def _decode_jxl_for_verify(*a, **k): return _common._decode_jxl_for_verify(_G, *a, **k)
_is_relative_to = _common._is_relative_to
_is_error_output = _common._is_error_output


_replace_suffix_token = _common._replace_suffix_token


# --- Disk-full abort ------------------------------------------------------
# The code of this section has ONE copy, in jxl_photo_common.py (AGENTS.md,
# "The common module"); the names below bind it here. Fix it there.
#
# A staging drive is usually a small, cheap SSD nobody watches, and it holds a
# whole destination folder's output until that folder's last file lands -- for
# a flat run (one destination) that is the ENTIRE batch. When it fills, cjxl and
# djxl still exit 0 while writing truncated files, the integrity check rejects
# each one, and the run grinds on: one error per remaining file, thousands of
# identical lines, none of them naming the disk. Latch the first one instead and
# let the queued work fall straight through.
_MIN_FREE_BYTES = 64 * 1024 * 1024
_abort_lock = threading.Lock()
_abort_reason = None
_ctrl_c_seen = False        # Ctrl+C pressed during this run (#702)
_ctrl_c_armed = True        # False while a planning still stops at once
_LIVE_CHILDREN = {}         # the tools running now, id -> Popen (C4: _kill_live_children)
# Set by a press that stops at once (_kill_live_children, A-092): no tool
# starts after it (_run_captured, _run_to_memory, the kept-open ExifTool).
# Emptied when a run's Ctrl+C handler is entered.
_STOP_TOOLS = set()


# (size, mtime_ns) of every source as this run was about to READ it, keyed by
# normcased absolute path. The delete gate runs only after the WHOLE pool has
# drained — hours, on a big batch — and a source re-exported in that window
# (an editor exporting into the tree, a scheduled run with Capture One open)
# was deleted without its new version ever being read: the 2026-10-08 audit
# reproduced it. Recorded when the work is handed to the pool; a source
# changed between that and the read is kept too, which only errs on the safe
# side. Cleared at the start of every run.
_source_identity = {}


def _record_source_identity(*a, **k): return _common._record_source_identity(_G, *a, **k)


def _source_changed_since_read(*a, **k): return _common._source_changed_since_read(_G, *a, **k)


# Round 122 (U-31): what is at a path a write or a delete decides on --
# absent, present or unreadable (never "absent" for a path it cannot see).
_path_state = _common._path_state
_sent_original_words = _common._sent_original_words
_PATH_ABSENT, _PATH_PRESENT = _common.PATH_ABSENT, _common.PATH_PRESENT
_PATH_UNREADABLE = _common.PATH_UNREADABLE


_changed_since = _common._changed_since


# What each planned output looked like when this run PLANNED it, keyed by its
# normcased absolute path: None = nothing there, (size, mtime_ns) = that file,
# False = could not be read. The overwrite guards judge an output once, at
# planning, and the swap comes later (hours, on a big batch): another run
# writing the same folder in between had its fresh archive replaced AFTER it
# verified it and deleted its source (#615, review 261110). Recorded right
# BEFORE the judgment, checked right before every swap. A path this run never
# recorded (a direct caller, a test) is not checked. Cleared per run.
_planned_outputs = {}
# The inputs whose marks _read_origin_inputs could not read this run
# (normcased absolute paths, rc8): their outputs carry no jxlphoto-origin, so
# the delete gate keeps them (_origin_unread_of). Cleared per run.
_ORIGIN_UNREAD = set()
# The names ending in a space or a dot this run's walks already WARNED about
# (A-098, _warn_unopenable_names): each said once, though an auto run walks
# the tree for JPEGs, PNGs and JXLs. Cleared per run.
_UNOPENABLE_NAMES_SAID = set()
# Round 115: the JXLs this run checked that carry no integrity record
# (_codesum_problem "none", normcased): said once at the end
# (_log_codesum_none). Cleared per run.
_CODESUM_NONE = set()


def _record_planned_outputs(*a, **k): return _common._record_planned_outputs(_G, *a, **k)


def _output_changed_since_planned(*a, **k): return _common._output_changed_since_planned(_G, *a, **k)


# (size, mtime_ns) of each JPEG/PNG SOURCE whose output already existed when
# this run planned it, keyed by the source's normcased absolute path; False =
# it could not be read then. The overwrite guards judge the pair at planning
# (the archive's checksum line against the source), and the worker came
# hours later: a JPEG edited in between was archived over the archive of its
# previous version — which the guard would have refused (A-017). Checked
# right before an existing output is replaced. Cleared per run.
_planned_source_ids = {}


def _record_source_ids_at_planning(pairs) -> None:
    """Remember the state of every JPEG/PNG source of `pairs` whose output
    exists now (A-017). Called with _record_planned_outputs, before the
    guards judge the pairs."""
    for src, out in pairs:
        if Path(src).suffix.lower() in JXL_EXTS:
            continue
        # Round 122 (U-31): an output that cannot be looked at is recorded
        # like one that exists (it used to be skipped as "absent").
        if _path_state(out) == _PATH_ABSENT:
            continue
        key = os.path.normcase(os.path.abspath(str(src)))
        if key in _planned_source_ids:
            continue
        try:
            st = os.stat(src)
        except OSError:
            _planned_source_ids[key] = False
        else:
            _planned_source_ids[key] = (st.st_size, st.st_mtime_ns)


_SOURCE_CHANGED_SINCE_PLANNED = ("the source changed after this run planned it (edited or "
                                 "re-exported during the run?) — the existing output was "
                                 "judged against its previous version and is left as it "
                                 "is; run again")


def _source_changed_since_planned(src):
    """Why an existing output must not be replaced from `src` now, or None
    (A-017). A source this run never recorded (its output did not exist at
    planning, a direct caller, a test) is not checked."""
    rec = _planned_source_ids.get(os.path.normcase(os.path.abspath(str(src))))
    if rec is None:
        return None
    if rec is False:
        return "the source could not be read when this run planned it"
    try:
        st = os.stat(src)
    except OSError as e:
        return f"the source could not be checked ({e})"
    if (st.st_size, st.st_mtime_ns) != rec:
        return _SOURCE_CHANGED_SINCE_PLANNED
    return None


def _refuse_if_source_changed(src, final_path) -> None:
    """Raise (the worker's handler removes the temp and reports the file as an
    error) when an EXISTING output would be replaced from a source that changed
    after this run planned it (A-017)."""
    if _path_state(final_path) == _PATH_ABSENT:
        return
    why = _source_changed_since_planned(src)
    if why:
        raise RuntimeError(f"REFUSING to replace {Path(final_path).name}: {why}")


_stat_identity = _common._stat_identity


def _refuse_if_changed_while_encoded(src, at_read) -> None:
    """Raise when the JPEG or PNG `src` is no longer the file its encode began
    with (`at_read`, its _stat_identity before the first read): #699's rule
    for the transcoder (#1114). Its JXL would hold the old version with a newer
    date, and every later sync would read it as up to date. One that is gone
    passes: its JXL may be the only copy now (_warn_if_source_gone)."""
    now = _stat_identity(src)
    if at_read is not None and now is not None and now != at_read:
        raise _NPFailure(NP_ENVIRONMENT,
                         "the source changed while it was being encoded (saved again or "
                         "re-exported?): this JXL would hold the old version — run again to "
                         "archive the new one")


def _warn_if_source_gone(src, at_read) -> None:
    """Said once per file, when its JXL is done."""
    if at_read is not None and _stat_identity(src) is None:
        logger.warning(f"  >The source disappeared while it was being encoded; its JXL is "
                       f"kept | {Path(src).name}")


def _swap_into_place(*a, **k): return _common._swap_into_place(_G, *a, **k)


def _flush_to_disk(*a, **k): return _common._flush_to_disk(_G, *a, **k)


def _reset_abort(*a, **k): return _common._reset_abort(_G, *a, **k)


def _aborted(*a, **k): return _common._aborted(_G, *a, **k)


def _signal_abort(*a, **k): return _common._signal_abort(_G, *a, **k)
def _ctrl_c_finishes_the_run(*a, **k): return _common._ctrl_c_finishes_the_run(_G, *a, **k)
def _end_if_interrupted(*a, **k): return _common._end_if_interrupted(_G, *a, **k)
def _interrupted(*a, **k): return _common._interrupted(_G, *a, **k)
_as_completed = _common._as_completed


def _abort_if_disk_full(*a, **k): return _common._abort_if_disk_full(_G, *a, **k)


def _promote_from_staging(*a, **k): return _common._promote_from_staging(_G, *a, **k)


# --- Directory-scan progress ----------------------------------------------
# The code of this section has ONE copy, in jxl_photo_common.py (AGENTS.md,
# "The common module"); the names below bind it here. Fix it there.
#
# Walking a large tree on a slow or network drive costs real time -- measured
# at 25s for 3312 files on an external drive with a cold OS cache -- and the
# run printed NOTHING between "Input: ..." and "Files found: N". Twenty-five
# silent seconds reads as a freeze, not as work, and the natural reaction is to
# kill the run. (The page analysis that follows was never the problem: it
# reports progress as it goes, and a warm cache brings it down from 39s to
# under 2s.)
#
# Silent on a fast scan: nothing is printed until the walk has already taken
# longer than a person would wait without wondering.
_SCAN_QUIET_SECONDS = 3.0
_SCAN_REPORT_EVERY = 3.0
# The gap grows by this factor after each report, up to the cap below. A fixed
# 3s gap has no ceiling on line count: a five-minute network scan produced 100
# lines, which is the same "wall of noise" problem in a different costume.
#
# 1.618 (the golden ratio) rather than 2: measured over a 25s scan -- the real
# cold-cache case -- phi and 2 both give 3 lines, while e and pi drop to 2,
# losing a checkpoint exactly where the pause is long enough to worry about.
# Past that the cap dominates anyway: over five minutes phi/2/e/pi land on
# 9/8/7/7 lines, so the factor is nearly free and the gentler one wins.
_SCAN_REPORT_FACTOR = 1.618
_SCAN_REPORT_MAX = 60.0
_SCAN_CHECK_INTERVAL = 512   # entries between clock reads


def _scan_state(*a, **k): return _common._scan_state(_G, *a, **k)


def _scan_tick(*a, **k): return _common._scan_tick(_G, *a, **k)


def _batch_read_state(*a, **k): return _common._batch_read_state(_G, *a, **k)


def _batch_read_tick(*a, **k): return _common._batch_read_tick(_G, *a, **k)


def _scan_done(*a, **k): return _common._scan_done(_G, *a, **k)


# --- Staging leftovers ------------------------------------------------------
# The code of this section has ONE copy, in jxl_photo_common.py (AGENTS.md,
# "The common module"); the names below bind it here. Fix it there.
_STAGING_PREFIX_RE = _common._STAGING_PREFIX_RE
# A file still being written belongs to a run in flight, possibly a CONCURRENT
# one sharing this directory. Only sweep what has been sitting still a while.
_STAGING_MIN_AGE_SECONDS = 3600


_fmt_size = _common._fmt_size


_staging_leftovers = _common._staging_leftovers


def _report_staging_leftovers(*a, **k): return _common._report_staging_leftovers(_G, *a, **k)


# --clean-staging of one run must not sweep the outputs ANOTHER run left
# waiting in a shared staging folder for their destination folder to finish
# (#578). Every run that writes into staging holds a locked
# `.jxlphoto-live-<id>` file there while it does; the sweep does nothing while
# a live process holds one. The name starts with a dot, so it never matches
# _STAGING_PREFIX_RE: it is never reported or swept as a leftover.
_STAGING_LIVE_PREFIX = ".jxlphoto-live-"
_STAGING_HOLDS = {}
# A live file this young counts as held even when it is not locked: its run
# may be between creating and locking it (261104 review, S3).
_STAGING_LIVE_GRACE_SECONDS = 60


_try_lock_nb = _common._try_lock_nb


_unlock_nb = _common._unlock_nb


def _staging_hold(*a, **k): return _common._staging_hold(_G, *a, **k)


def _holds_staging(*a, **k): return _common._holds_staging(_G, *a, **k)


def _staging_used_by_another_run(*a, **k): return _common._staging_used_by_another_run(_G, *a, **k)


def _clean_staging(*a, **k): return _common._clean_staging(_G, *a, **k)


_validate_export_folder_name = _common._validate_export_folder_name


_marker_matches = _common._marker_matches


# --------------------------------------------─
# USER SETTINGS - GENERAL
# --------------------------------------------─

# Default behaviors (can be overridden by CLI)
TRANSCODE_DEFAULT_MODE = 0
# 0 = in-place (same folder as source) [default, consistent with TIFF scripts]
# 1 = subfolder (converted_jxl/ or recovered_jpeg/)
# 8 = in-place recursive (for batch)

CONVERT_DEFAULT_MODE = 0
# 0 = in-place (same folder as source)
# 1 = subfolder inside each source folder (converted_jxl/ or recovered_jpeg/)
# 2 = suffix folder (source_converted/)

# Output settings
PNG_DEFAULT_BIT_DEPTH = 16
# 16 = default for PNG (preserves full data, your archival workflow)
# 8 = optional for web compatibility

JPEG_DEFAULT_QUALITY = 95
# 1-100, 95 = high quality archival

# Transcode settings (lossless JPEG <-> JXL)
CJXL_EFFORT = 7
# Compression effort (1-10). 7 = sweet spot for photos.
# Does NOT affect quality in lossless mode.

CJXL_BUFFERING = None
# [libjxl >= 0.12 only] Encoder buffering level passed to cjxl on pixel-encode
# paths (lossy convert). None (default) = do not pass the flag (cjxl default 2
# is the fast path; 0 is ~1.2% smaller but ~6x slower on large images).
# See the detailed comment in jxl_tiff_encoder.py.
# Ignored automatically when cjxl is < 0.12 (flag doesn't exist there).

COMPRESS_METADATA_BOXES = False
# How the EXIF and XMP copied from a JPEG are stored in the JXL.
# False (default) — plain boxes: IrfanView (and any reader without Brotli)
#   shows the EXIF. They take the same room they took in the JPEG.
# True — Brotli-compressed (brob) boxes, cjxl's own default: a few KB smaller
#   per photo (see docs/behavior_and_limitations.md for measured numbers),
#   but IrfanView then shows no EXIF at all, and --repair-jbrd leaves the
#   EXIF layout alone. The rebuilt JPEG is byte-identical either way.
# Can also be set via --compress-metadata.

JPEG_ORIENTATION = "original"
# [JXL -> JPEG] How a JXL whose photo was a ROTATED JPEG (EXIF Orientation
# 2-8) comes back as a JPEG.
# "original" (default) — as the camera wrote it: the pixels in their stored
#   order and the original EXIF Orientation (6, 8, ...). Needs ImageMagick;
#   without it the JPEG comes out upright, with a warning.
# "upright" — the pixels turned upright and EXIF Orientation 1 (what v2.25.3
#   wrote).
# A PNG always comes out upright (many viewers ignore a PNG's orientation),
# and so does the decoder's TIFF. The bit-exact recovery of a JPEG archive is
# not affected: it returns the original file. Also: --jpeg-orientation.

AUTO_REPAIR_JBRD = False
# [JXL -> JPEG lossless decode, djxl >= 0.12]
# True — when djxl --reconstruct_jpeg fails on a jbrd JXL (the v2.0.0-v2.0.3
#   XMP-marker damage), repair a COPY of the file (strip the toolkit markers,
#   retest) and decode the JPEG from that copy. The JXL on disk is NEVER
#   modified: healing the archive itself is --repair-jbrd's job. The recovered
#   JPEG has identical image data but re-serialized XMP bytes, so it is NOT
#   bit-identical to the original JPEG — and the delete gate never deletes
#   that source JXL in the same run.
# False (default) — the file is reported as an error, with a hint pointing at
#   both remedies.
# Can also be set via --auto-repair-jbrd.

STORE_MD5 = True
# Store MD5 checksums during transcode encode (for verify during decode)

PROVENANCE_CHECK = "path"
# How an EXISTING output is matched to the source about to replace it.
# With DELETE_SOURCE in modes 2/4/5/6/7 (which drop folder structure, so two
# sources in different folders resolve to the same output) EVERY existing
# output must prove it came from this source; without this a second run
# overwrote the first archive and deleted both originals. Every other
# --sync/--overwrite run still refuses to overwrite an output that is
# provably another source's (see _foreign_overwrite_filter): the overwrite is
# the loss when an earlier run already deleted that other source (#268).
# "path" (default) compares the recorded LOCATION; "content" also accepts
# matching source bytes, so it survives MOVED folders. See _provenance_ok.
#
# NOTE: the JXL -> JPEG LOSSLESS path writes no marker. Its output has to
# stay byte-identical to the original JPEG, and injecting XMP would break
# exactly the promise that path exists to keep. It uses checksums.md5
# instead: the stored hash IS the original JPEG, so an existing output that
# matches it came from this JXL.

OVERWRITE_GUARD = True
# Refuse to OVERWRITE an existing output whose jxlphoto-src marker names a
# DIFFERENT source (every run, every mode — #496-#499). That protects the
# only copy of a photo when an earlier run deleted its source and a different
# photo with the same name now lands on its output.
# The marker records the source's full PATH, so a renamed or moved folder
# reads as "a different source" too: re-exporting a photo after renaming its
# folder is refused. If you never delete sources with this toolkit and you
# rename folders, set False (or pass --no-overwrite-guard). Never combined
# with --delete-source: that run exits 2. Still refused with the guard off:
# a lossless JPEG archive (jbrd) of another JPEG, a TIFF that is an original
# master or was edited (decoder), a file that is not one of a derivative
# run's own outputs. Details: docs/behavior_and_limitations.md, "Renamed
# folders and the overwrite guard".

NEW_EXPORT = "refuse"
# A JPEG that was exported again, where its JXL is the exact archive of the
# export before it (JPEG -> JXL without loss only). That JXL is the only file
# that gives the older JPEG back, so:
# "refuse"  - it stays, the new JPEG is not converted, the run ends with exit 1.
# "replace" - the old JXL is moved whole into a folder of its own in
#             "jxl-photo set aside" on the same drive, "<date and time> older
#             JXLs, keep" (its journal says from where; --set-aside-back puts it
#             back while its place is free), then the new one takes its place.
#             Only when both name a capture time, the times are equal, the two
#             have the same size in pixels (or are turned by 90 degrees), and
#             the pictures show the same scene. Anything else is refused as
#             before, with the reason. Without a fraction of a second in both,
#             two frames of a burst can pass for one photo.
#             Ten or more, and over half of the JXLs of a run (of a whole folder
#             list, in the wizard), are never replaced at once: they stay, are
#             named, exit 1. --new-export-yes N, by hand, says yes to up to N.
# Never with --delete-source. Per run: --new-export. Not taken from the settings
# overlay. Details: docs/behavior_and_limitations.md, "A JPEG exported again".

UNDATED_OTHER_SCENE = "refuse"
# Only in a run that deletes its sources, or where an original was set aside
# ("jxl-photo set aside") or deleted from there, and only where no camera wrote
# the capture time of both the file and the output it would write over (film
# scans: no time, or one given to the whole roll). That output can be the only
# copy of an older photo, so it must be proven that the two are one photo:
# the same bytes, the same picture, or a PNG that was made from that very JXL.
# Likeness is no proof. Not proven, also a photo that was only edited since:
# "refuse"  - nothing is written, both files stay, the run ends with exit 1.
# "replace" - the older one is written over; the log names each (WARNING).
# Two different capture times are never replaced so. Per run:
# --undated-other-scene. Not taken from the settings overlay. Details:
# docs/behavior_and_limitations.md, "Another photo of the same name".

ON_IMPERFECT = "list"
# What to do with a JPEG or PNG that does not become a perfect JXL (since
# v2.31.2; --on-imperfect sets it for one run). "list" names it (the end of
# the run, --summary-json, jxlphoto_not_perfect.txt). "complete" also sends
# the ORIGINAL into the JXL's folder (same name) when part of the picture is
# left out (an HDR gain map, a Motion Photo) or there is no JXL; "all" also
# when only metadata is left out. Sent = always COPIED: the source stays where
# it is, also in a run that deletes. The JPEG/PNG -> JXL direction only. The per-class
# flags --on-left-out / --on-content-out / --on-failed refine it.
# docs/guide_complete_destination.md. Not in the settings overlay: chosen here
# or on the command line (photo-backup runs with "list").

DELETE_SKIPPED = False
# [DELETE_SOURCE only] Also delete sources whose output ALREADY EXISTS — the
# files this run reports as SKIP.
#
# Without it an archive interrupted between the conversion and the unlink can
# never be finished: the leftover is skipped on every later run, and a skip
# blocks the delete, so it stays until everything is redone with --overwrite.
#
# A SKIP proves far less than a conversion. A conversion means "this run wrote
# the file AND it passed the integrity check". A skip means only "a file with
# that NAME exists and its mtime is not older than the source", and mtime is not
# content: it reads "newer" after a copy, a backup restore or a touch, and says
# nothing about whether that output came from THIS file.
#
# What stands in its place depends on the direction, and the difference is large
# enough that the two are not the same feature:
#
#   * LOSSLESS transcode (JPEG <-> JXL) — checksums.md5 holds the SOURCE's md5
#     keyed by the OUTPUT's name, so provenance can be PROVEN: hash the source
#     and compare. That is stronger than any pixel comparison and cheaper (no
#     decode). Applied whenever a checksum exists.
#   * LOSSY convert (JXL -> JPEG/PNG, or PNG/JPEG -> JXL lossy) — nothing can
#     be re-derived, but every lossy output this script writes carries the
#     jxlphoto-src/srcsum provenance marker of its source. The gate requires
#     that marker to MATCH (the encoder's E-1 rule), plus the structural check:
#     a same-named file from anywhere else (a camera JPEG next to its archived
#     master, say) never certifies a deletion. Markerless outputs (written
#     before the markers, or by another tool) keep their source.

DELETE_SOURCE = False
# Delete source after successful encode/decode, in ANY mode.
# WARNING: irreversible. Only enable after testing on a small batch.

DELETE_SOURCE_REQUIRE_MD5 = True
# [encode direction] False lets a JPEG be deleted without its checksums.md5
# line, on the reconstruction's proof alone. The decode direction (JXL -> the
# original JPEG) always needs the line: there the rebuilt JPEG has nothing
# else to be compared with (rc7, T1).
DELETE_CONFIRM = True

VERIFY_LOSSY_MIN_MEAN_RATIO = 0.7
VERIFY_LOSSY_MIN_PSNR = 25.0
# [delete gate, JPEG/PNG -> lossy JXL] Round 114 (U-07): before a JPEG or PNG
# is deleted, its JXL is decoded and compared with it -- a lossless JXL must
# give the same pixels, a lossy one the decoded mean within this factor of the
# source's in both directions and at least this PSNR (dB). The mean ratio is
# the encoder's and the recompressor's floor; the PSNR floor is 25 dB at ANY
# distance (round 124, the owner's call: the encoder's table by distance --
# 32/25/22/20 -- stays theirs; a JPEG or PNG made lossy at d=1 or 2 stays well
# above 25 dB, and 20 dB let a visibly wrong copy through). They tell a decode
# of ANOTHER picture, or a half-grey one, from a faithful lossy copy. Needs numpy and imagecodecs (the owner's
# decision D-14): without them, or when the two cannot be compared (a CMYK
# JPEG, a JXL djxl does not return in the source's colours), the source is kept.

# Paths
TEMP_DIR = None
# None = system temp. Set to custom path if needed.
# No '%' in its path (nor in the system temp's when None): ExifTool reads it
# as a format code, so a run with one stops before its first file (v2.31.0).

CODEC_TIMEOUT = 900
# Timeout (seconds) for each cjxl/djxl/magick invocation. 600s can be tight
# for very large images (45-100MP) with many workers competing for CPU/disk;
# a timeout becomes a per-file error (output cleaned up), never a hung batch.

EXIFTOOL_TIMEOUT = CODEC_TIMEOUT
# Timeout (seconds) for each per-file exiftool call (metadata read/copy,
# markers). Same patience as the codec: with many workers on a busy hard disk
# a metadata rewrite can stall for minutes, and the old 15-180 s limits turned
# good files into errors (2026-10-06: twelve exiftool timeouts in one run, all
# reported as a codec timeout). The planning-time batch reads use the two
# EXIFTOOL_BATCH_* settings below instead.

EXIFTOOL_STAY_OPEN = True
# Windows: keep ExifTool open (-stay_open) and send it the per-file commands,
# instead of starting it for each one (~0.2 s per start). Same commands, same
# answers. False = one ExifTool per command, as before v2.31.0.

# Planning-time exiftool BATCH reads (markers of up to 400 files per call).
# A batch is stopped only when exiftool has printed nothing for
# EXIFTOOL_BATCH_STALL seconds (a hang), or after EXIFTOOL_BATCH_TIMEOUT
# seconds in all. A slow disk keeps printing and is left to finish: the
# old fixed 180 s per batch lost every batch of a 2025 library on a busy
# disk (#537).
EXIFTOOL_BATCH_STALL = 180
EXIFTOOL_BATCH_TIMEOUT = 1800

TEMP2_DIR = None
# Staging directory for output files during conversion
# Example: r"E:\staging_jxl"

VERIFY_STAGING_COPY = True
# A move out of staging to ANOTHER drive is a copy. True -> the copy is read
# back and compared with the staged file (size + MD5) before it takes the final
# name, in every run. False -> only in a run that deletes its sources (there
# the comparison always runs, whatever this says). One drive: a rename, never
# compared (nothing to compare).

# ImageMagick detection (auto, do not modify)
MAGICK_AVAILABLE = shutil.which("magick") is not None

# ExifTool detection - try both name variants
_exiftool_cmd = None

_marker_anchor_index = _common._marker_anchor_index

def _get_exiftool_cmd(*a, **k): return _common._get_exiftool_cmd(_G, *a, **k)

_tool_version = _common._tool_version
def _warn_if_version_unknown(*a, **k): return _common._warn_if_version_unknown(_G, *a, **k)
def _warn_if_temp_path_long(*a, **k): return _common._warn_if_temp_path_long(_G, *a, **k)

_tool_at_least = _common._tool_at_least
_keep_alpha_flags = _common._keep_alpha_flags

def _cjxl_buffering_flag():
    """--buffering flag for cjxl >= 0.12; empty list otherwise (flag doesn't exist there).

    Probes the bare "cjxl" while jxl_tiff_encoder.py probes _get_cjxl_cmd():
    NOT drift. This script invokes the bare "cjxl" everywhere (there is no
    configurable path here), so it must version-check the binary it actually
    runs. Pointing this at an accessor that does not exist in this module would
    be the bug, not the fix — deliberately kept out of SHARED_HELPERS.
    """
    if CJXL_BUFFERING is not None and _tool_at_least("cjxl", 0, 12):
        return [f"--buffering={CJXL_BUFFERING}"]
    return []

# cjxl Brotli-compresses the Exif/xml boxes it copies from a JPEG (brob
# boxes) unless told not to, and IrfanView then shows no EXIF at all (#562).
# Plain boxes cost the few KB the JPEG itself spent on them; a JPEG rebuilt
# with --reconstruct_jpeg is byte-identical either way. libjxl 0.7+.
_PLAIN_BOXES_FLAG = ["--compress_boxes=0"]


def _compress_api(dkind: str) -> str:
    """Round 121's check N-1: the ExifTool `-api Compress=` of the commands
    that lay a JXL's boxes out (the EXIF block and the XMP edits):
    `--compress-metadata` (COMPRESS_METADATA_BOXES) makes them Brotli (`brob`)
    on the lossy route too, as on the lossless one (_metadata_boxes_flag);
    plain otherwise (IrfanView reads no `brob`, #562). A JPEG/PNG: 0."""
    return "Compress=1" if (COMPRESS_METADATA_BOXES and dkind == "jxl") else "Compress=0"


def _metadata_boxes_flag():
    """cjxl's --compress_boxes as COMPRESS_METADATA_BOXES asks."""
    return ["--compress_boxes=1"] if COMPRESS_METADATA_BOXES else _PLAIN_BOXES_FLAG


def _jpeg_archive_flags():
    """cjxl flags that keep a lossless JPEG archive (jbrd) rebuildable bit for
    bit by EVERY djxl, not only by the one that wrote it (#669).

    cjxl 0.13 marks the archive of a 4:4:4 or gray JPEG for LF smoothing by
    default; djxl 0.12 and 0.11 apply that smoothing when they rebuild the JPEG
    too (libjxl #4931, fixed in 0.13) and gave back another file for 15 of the
    76 JPEG fixtures. With the mark off, djxl 0.11.2, 0.12.0 and 0.13.0 all
    rebuild the 76 bit for bit, at the same size. The flag exists from 0.13 on;
    this script runs the bare "cjxl" everywhere, so that is the one probed."""
    return ["--jpeg_reconstruction_lfs=0"] if _tool_at_least("cjxl", 0, 13) else []

_MIN_EFFECTIVE_DISTANCE = _common._MIN_EFFECTIVE_DISTANCE
_MIN_EFFECTIVE_DISTANCE_PRE_012 = _common._MIN_EFFECTIVE_DISTANCE_PRE_012


_min_effective_distance = _common._min_effective_distance
_known_distance_floor = _common._known_distance_floor
_effective_distance = _common._effective_distance


def _warn_distance_clamp(*a, **k): return _common._warn_distance_clamp(_G, *a, **k)


# Leftover temps of an interrupted run (#546). Every output is written to a
# '<uuid>_<name>.tmp' beside it (or rewritten through one) and renamed into
# place; a run killed in between (an idle-timeout kill, Ctrl+C, a power cut)
# leaves that temp behind. Its .tmp suffix keeps every scan from adopting it,
# but nothing removed it either, and it can be a complete master's size. Each
# run removes, right after planning, the leftover temps of the outputs it is
# about to write: those cannot belong to a live run (two writers on one output
# is what the duplicate-output abort exists to stop). The temps of any other
# output, and files without the 32-hex-digit prefix, are never touched.
# rc8 (Fable's C5): ExifTool's own temp of one of ours, "<temp>_exiftool_tmp"
# (left by an ExifTool killed while it rewrote the temp), is one too.
_ORPHAN_TEMP_RE = re.compile(
    r"^(?:[0-9a-f]{32}_)+(?:repair_)?(.+?)(?:\.tmp)+(?:_exiftool_tmp)?$")


def _sweep_orphan_temps(*a, **k): return _common._sweep_orphan_temps(_G, *a, **k)


def _abort_on_duplicate_outputs(*a, **k): return _common._abort_on_duplicate_outputs(_G, *a, **k)

_argfile_safe = _common._argfile_safe


_struct_escape = _common._struct_escape


_history_mime = _common._history_mime


def _history_args(*a, **k): return _common._history_args(_G, *a, **k)


def _guard_refusal_hint(*a, **k): return _common._guard_refusal_hint(_G, *a, **k)


# Charset directives for exiftool argfiles:
# - FileName=UTF8: file paths in the argfile are UTF-8.
# - UTF8: tag VALUES read/written are UTF-8 (non-ASCII metadata round-trips
#   without codepage corruption).
_ARGFILE_CHARSET = "-charset\nFileName=UTF8\n-charset\nUTF8\n"
# Does this exiftool report a status per command? {exiftool command: bool},
# asked once (_exiftool_batch_ok): what EXIFTOOL_STAY_OPEN needs.
_EXIFTOOL_BATCH = {}
# The kept-open ExifTool processes of this script (EXIFTOOL_STAY_OPEN).
_EXIFTOOL_POOL = _common._ExiftoolPool()
# --serve (_common._serve): the log every job of a serve process writes to;
# what one run keeps about the files it saw, emptied before each job (a file
# rewritten between two jobs with the same size and date is read again; the
# outputs a run planned, normally cleared at its end); the facts about the
# tools a serve process keeps on purpose; this script's options a serve
# process refuses (maintenance modes).
# Round 124 (D-5): the metadata check's verdicts of this run -- a source
# whose output left out what its route cannot carry (normcase(abspath) ->
# what, _metadata_left_out: every delete gate keeps it), and the outputs
# counted for the summary line. Run state, cleared per run.
_METADATA_LEFT_OUT = {}
_METADATA_LEFT_OUT_FILES = set()
# Round 126: the list of every source that did not become a perfect output
# (_note_not_perfect, common): its entries, the (source -> output) pairs this
# run planned, and the entries of the run that ended (a serve answer). Run
# state, in _SERVE_FILE_CACHES.
_NOT_PERFECT = {}
_NOT_PERFECT_HANDLED = {}
_NOT_PERFECT_LAST = []
_NOT_PERFECT_WHAT = "output"
# Round 127: what this run sends (_configure_sending, common): its classes,
# its arguments, the sources' own names and the counts. Run state.
_SEND_STATE = {}
_METADATA_UNEXPECTED_FILES = set()
# Round 124 (round 121's N-3): the outputs whose XMP ExifTool copied BY NAME
# (the block refused, unreadable back, too large, or not editable): their
# XMP differences are said per file and keep the source (_REPORTED's
# "if_xmp_by_name"), never the file's error. normcase paths; run state.
_XMP_BY_NAME = set()
# Round 124: the outputs whose EXIF went tag by tag (the block refused or
# unreadable: _ExifPlan's "tags" route). ExifTool's copy by name leaves out
# what it rebuilds itself (YCbCrPositioning, ComponentsConfiguration with
# NoMandatory): said per file, the source kept ("if_exif_by_tag").
_EXIF_BY_TAG = set()
_SERVE_LOG = None
# Round 130: the sources this run refused because their output's name holds
# another photo (_refuse_another_photo). Run state.
_OTHER_PHOTOS = set()
# What this run goes on to write over without asking for a proof (_find_other_photos'
# `unasked`), for the line at its end (_common._over_unproven). Run state.
_OVER_UNASKED = {}
# What it skips although the output there does not say that it is that source's: the
# counts (_common._settle_skips). Run state.
_SKIPS = {}

# How this run lets a proven source go ("delete", "aside" or nothing), read by
# the gates through _let_source_go; and a run that sets originals aside, or only
# looks (jxl_photo_common, "Setting originals aside"). Run state.
_LET_GO = {"how": None}
_ASIDE = {}
_LINKS = None              # the links of this run, in modes 6 and 7 (_common._RunLinks)

# {normcase(JXL): what was found out about it} of the archives this run may set
# aside for a new export of the same photo (--new-export replace), then the
# folder they go to and how many went. Run state.
# _CHECKSUMS_STUCK: the checksums.md5 that stayed refused in this run.
_NEW_EXPORTS = {}
# What the wizard says of the other folders of the same list, (how many JXLs they would
# replace, how many they have), and the number of --new-export-yes; how many older JXLs
# _mend_cut_exports put back, and how many wait.
_NEW_EXPORT_STEP = {"others": (0, 0), "yes": None}
_CUT_EXPORTS = {}
_UNFINISHED_EXPORTS = {}        # normcase(out) -> where the old JXL waits (a run was stopped)
_CHECKSUMS_STUCK = set()
_ASIDE_RUN = {}
_ASIDE_RUN_LOCK = threading.RLock()


def _let_source_go(*a, **k): return _common._let_source_go(_G, *a, **k)
_SERVE_FILE_CACHES = ("_NOT_PERFECT", "_NOT_PERFECT_HANDLED", "_NOT_PERFECT_LAST",   # round 126
                      "_OTHER_PHOTOS",                      # round 130
                      "_OVER_UNASKED", "_SKIPS",
                      "_SEND_STATE",                        # round 127
                      "_PIXEL_VERDICTS",                       # round 126: per run
                      "_content_id_cache", "_JXLINFO_CACHE", "_SOURCE_TAGS_CACHE",
                      "_planned_outputs", "_JXLINFO_NOTES",     # notes once per JOB (#711)
                      "_ORIGIN_UNREAD", "_EDITED_REPLACED", "_AUTO_OUTPUT_OVERRIDE",
                      "_planned_source_ids",                    # A-017: per run
                      "_UNOPENABLE_NAMES_SAID",                 # A-098: per run
                      "_RECOVERED_TWIN_PROOFS",                 # A-058 (R8c): per run
                      "_CODESUM_NONE",                          # round 115: per run
                      "_METADATA_LEFT_OUT", "_METADATA_LEFT_OUT_FILES",
                      "_METADATA_UNEXPECTED_FILES", "_XMP_BY_NAME",
                      "_EXIF_BY_TAG")                           # round 124: per run
_SERVE_TOOL_FACTS = ("_EXIFTOOL_BATCH",)
# --auto-repair-jbrd too (the owner's decision #14): a serve process never
# runs a mode that rebuilds a jbrd archive, by its flag or by its setting
# (_SERVE_REFUSED_SETTINGS, read by _serve_refusal as it reads DELETE_SOURCE).
_SERVE_REFUSED = ("repair_jbrd", "answer", "only", "quick", "auto_repair_jbrd", "set_aside_look")
_SERVE_REFUSED_SETTINGS = ("AUTO_REPAIR_JBRD",)


# Captured at import: some tests replace this module's `subprocess` with a stub.
_DEVNULL = subprocess.DEVNULL
_CompletedProcess = subprocess.CompletedProcess


_LONG_PATH_THRESHOLD = _common._LONG_PATH_THRESHOLD


_long_codec_paths = _common._long_codec_paths


_ansi_encodable = _common._ansi_encodable


def _argfile_via_stdin(*a, **k): return _common._argfile_via_stdin(_G, *a, **k)


def _run_captured(*a, **k): return _common._run_captured(_G, *a, **k)


def _run_to_memory(*a, **k): return _common._run_to_memory(_G, *a, **k)


_stderr_tail = _common._stderr_tail
_without_paths = _common._without_paths


def _exiftool_source(*a, **k): return _common._exiftool_source(_G, *a, **k)


_EXIF_UNSAFE_TAGS = _common._EXIF_UNSAFE_TAGS


def _run_exiftool_argfile(*a, **k): return _common._run_exiftool_argfile(_G, *a, **k)


def _exiftool_batch(*a, **k): return _common._exiftool_batch(_G, *a, **k)


_RELATION_BATCH_HEAD = _common._RELATION_BATCH_HEAD


SRC_PREFIX = "jxlphoto-src:"
SRCSUM_PREFIX = "jxlphoto-srcsum:"
# The coded image of a JPEG/PNG export, as this tool wrote it (L2): a later
# run never writes over one that was edited since. The decoder's token for a
# TIFF, in the form "c1:<md5>" (_coded_image_sum). Never written into a JXL
# (a lossless archive of an export holds the JPEG's own XMP as it is, token
# included: harmless, only a JPEG/PNG/TIFF is judged by it).
PIXSUM_PREFIX = "jxlphoto-pixsum:"
# Must match the encoder's SRC_XMP_PREFIX / SRCSUM_XMP_PREFIX: they record
# WHICH source made an output, so a later run can refuse to overwrite one
# archive with a different file that happens to share its name.
ICC_PROFILE_PREFIX = _common.ICC_PROFILE_PREFIX
# Must match the encoder's: the ORIGINAL ICC profile in dc:Relation as
# "jxlphoto-iccprofile:<base64>" (XMP CreatorTool "ICC:<base64>" in JXLs
# written up to v2.18.x). Read as the source profile of a decode; never left
# in a delivered JPEG/PNG, whose profile is in the normal place.
TIFFTAG_PREFIX = "jxlphoto-tifftag:"
# Must match the encoder's TIFFTAG_XMP_PREFIX: a TIFF tag of the master's
# source that only a JXL -> TIFF decode writes back (the IPTC and Photoshop
# blocks, a scanner's private tags), as hex. Never left in a delivered
# JPEG/PNG (v2.28.0): nothing reads it there.
DROPPEDPAGE_PREFIX = _common.DROPPEDPAGE_PREFIX
# A thumbnail page left out of the master (A-026): the same rule as
# TIFFTAG_PREFIX — only a JXL -> TIFF decode reads it.
_GAIN_MAP_XMP_REMOVAL = ["-XMP-hdrgm:all=", "-XMP-GContainer:all="]
# The XMP that announces an HDR gain map (Android's Ultra HDR): removed from
# every output of the convert path, which never holds the gain map itself.
_MOTION_PHOTO_XMP_REMOVAL = [f"-XMP-GCamera:{t}=" for t in (
    "MotionPhoto", "MotionPhotoVersion", "MotionPhotoPresentationTimestampUs",
    "MicroVideo", "MicroVideoVersion", "MicroVideoOffset",
    "MicroVideoPresentationTimestampUs")]
# The same for a Motion Photo's video (rc8, Fable's L3): no output of the
# convert path holds it; the other GCamera tags stay.
ORIGIN_PREFIX = _common.ORIGIN_PREFIX
ORIENTATION_PREFIX = "jxlphoto-orientation:"
# dc:Relation token: the EXIF Orientation (2-8) of the JPEG this photo came
# from, written by the recompressor when its re-encode turns the pixels
# upright (the codestream then says 1). Read here to give a JPEG its original
# orientation back (JPEG_ORIENTATION); never left in a delivered JPEG/PNG.
_TOOLKIT_MARKER_NAMESPACE = _common._TOOLKIT_MARKER_NAMESPACE
# An encode record anywhere in Description/Software: the input came from this
# toolkit (an older version, before the origin marker existed).
_ORIGIN_RECORD_RE = re.compile(r"(?:^|\|)\s*cjxl d=", re.MULTILINE)


# --- Provenance: which source made this output -----------------------------
# The code of this section has ONE copy, in jxl_photo_common.py (AGENTS.md,
# "The common module"); the names below bind it here. Fix it there.
_COLLAPSING_MODES = _common._COLLAPSING_MODES


_run_collapses_structure = _common._run_collapses_structure


_source_path_id = _common._source_path_id


# {(normcased path, size, mtime_ns): sha256 digest} for the run. A multi-page
# TIFF is converted one PAGE at a time and each page asked for its source's
# content id, so a 700 MB three-page scan was read 2.1 GB worth of times to
# produce the same hash three times over.
#
# Keyed on size and mtime as well as the path, so a source edited mid-run is
# never served a stale hash. No lock: two threads racing compute the SAME value
# and the second store is a no-op.
_content_id_cache = {}


def _file_digest_cached(*a, **k): return _common._file_digest_cached(_G, *a, **k)


def _file_content_id(*a, **k): return _common._file_content_id(_G, *a, **k)


def _read_source_markers_batch(*a, **k): return _common._read_source_markers_batch(_G, *a, **k)


def _read_derived_markers_batch(*a, **k): return _common._read_derived_markers_batch(_G, *a, **k)


def _read_all_source_marker_values(jxl_path: Path):
    """EVERY jxlphoto-src / jxlphoto-srcsum VALUE in dc:Relation, in file order.

    `_read_source_markers_batch` keeps only the LAST value of each (all that
    provenance matching ever needs), so it cannot tell --repair-jbrd how many
    marker pairs a damaged file carries. A file written by v2.0.0-v2.0.3 through
    more than one pass can hold several ids; stripping only the last left the
    reconstruction broken and the file reported STILL BROKEN though it was
    repairable. Returns (src_values, srcsum_values); a read failure comes back
    empty (the caller then falls back to whatever it already read, and the
    post-repair reconstruction test is the real proof).
    """
    srcs, srcsums = [], []
    try:
        r = _run_exiftool_argfile(["-j", "-s", "-s", "-XMP-dc:Relation",
                                   str(jxl_path)], timeout=EXIFTOOL_TIMEOUT)
        data = json.loads(r.stdout) if r.stdout else []
    except Exception:
        return [], []
    rel = None
    for entry in data:
        if isinstance(entry, dict) and "Relation" in entry:
            rel = entry["Relation"]
            break
    if rel is None:
        return [], []
    values = rel if isinstance(rel, list) else [str(rel)]
    for token in values:
        token = str(token).strip()
        if token.startswith(SRC_PREFIX):
            srcs.append(token[len(SRC_PREFIX):])
        elif token.startswith(SRCSUM_PREFIX):
            srcsums.append(token[len(SRCSUM_PREFIX):])
    return srcs, srcsums


def _inherited_marker_removal_lines(out_path: Path) -> list:
    """'-XMP-dc:Relation-=' lines for every jxlphoto-src/srcsum value that
    _copy_metadata carried over from the SOURCE into `out_path`.

    Goes in the SAME exiftool call that writes this output's own pair
    (_provenance_marker_args): exiftool applies -= and += on the bag together,
    so the output ends with exactly one pair — its own — or, if the call fails,
    exactly as before. A JPEG decoded from a master used to carry the master's
    pair (naming the TIFF) next to its own (naming the JXL); every reader keeps
    the LAST value, so no gate erred, but one that kept the first would have
    let a decode prove the TIFF archived. A read failure returns [] (the old
    two-pair behaviour, still correct for every reader)."""
    srcs, srcsums = _read_all_source_marker_values(out_path)
    lines = []
    for value in dict.fromkeys(srcs):
        lines.append("-XMP-dc:Relation-=" + SRC_PREFIX + _argfile_safe(value))
    for value in dict.fromkeys(srcsums):
        lines.append("-XMP-dc:Relation-=" + SRCSUM_PREFIX + _argfile_safe(value))
    return lines


def _provenance_ok(*a, **k): return _common._provenance_ok(_G, *a, **k)


def _provenance_proves_archive(*a, **k): return _common._provenance_proves_archive(_G, *a, **k)


def _provenance_marker_args(*a, **k): return _common._provenance_marker_args(_G, *a, **k)


def _read_origin_inputs(*a, **k): return _common._read_origin_inputs(_G, *a, **k)
def _origin_unread_of(*a, **k): return _common._origin_unread_of(_G, *a, **k)


_origin_for_output = _common._origin_for_output


def _meta_kind(path) -> str:
    """"jxl", "jpeg" or "png": what `path` holds, read from its first bytes
    (A-020: never the name alone), the name only when they say nothing."""
    try:
        with open(path, "rb") as f:
            head = f.read(12)
    except OSError:
        head = b""
    if head[:2] == b"\xff\x0a" or head == b"\x00\x00\x00\x0cJXL \x0d\x0a\x87\x0a":
        return "jxl"
    if head[:2] == b"\xff\xd8":
        return "jpeg"
    if head[:8] == _PNG_SIGNATURE:
        return "png"
    suffix = Path(path).suffix.lower()
    return "jxl" if suffix in JXL_EXTS else "png" if suffix == ".png" else "jpeg"


def _copy_metadata(src_path: Path, dst_path: Path, upright: bool = True,
                   extra=(), before_final=None, final_lines=None, name=None) -> None:
    """Copy the source's EXIF and XMP into a lossy output with exiftool.

    Round 121 (U-12, U-15, U-19, U-20, U-22): the XMP goes in as ONE block
    (_xmp_copy_args) and the EXIF as the source's block AS STORED, in the
    LAST command (_ExifPlan), with every other line of that command: the
    gain-map and Motion Photo XMP removals, the clean-up of the copied
    tokens, `extra` (the caller's lines; its EXIF edits -- the orientation,
    the sizes, the Interop clear -- are taken out and made on the block
    itself) and `final_lines()` (called after `before_final()`, both after
    the XMP copy: lines that read the output; `name`, the final file's, for
    the log lines). Nothing is written after
    that command (ExifTool lays a JXL's Exif box out again at any write and
    refuses every write after maker notes it cannot parse). A JXL output
    loses cjxl's copy of the EXIF first (_drop_exif_boxes); a JPEG/PNG
    output, the codec's (the caller: _drop_jpeg_codec_metadata,
    _drop_djxl_png_profiles). The EXIF read back must be the block written,
    else the file's error.

    Raises RuntimeError when exiftool fails (#571): the caller turns that into
    an ERROR for the file, so a --delete-source run keeps the source instead
    of deleting it behind an output that lost its metadata or its markers.
    Also strips the ICC copy the TIFF encoder writes for TIFF round-trips —
    the jxlphoto-iccprofile token in dc:Relation, and the 'ICC:<base64>' blob
    in XMP CreatorTool of files written up to v2.18.x: it bloats delivered
    JPEG/PNGs and, after an ICC conversion, points at the wrong profile.
    """
    if shutil.which(_get_exiftool_cmd()) is None:
        return
    skind, dkind = _meta_kind(src_path), _meta_kind(dst_path)
    name = name or Path(dst_path).name
    # #623: out of a JXL whose codestream carries an orientation, the pixels
    # are already turned; the copied EXIF Orientation is reset to 1, and the
    # IFD1 thumbnail and the EXIF dimensions follow the upright pixels (A-036)
    # unless the caller turns them back (`upright` False).
    _reset = (_orientation_reset_args(src_path, upright=upright) if skind == "jxl" else [])
    reset_lines, reset_edits = _exif_edit_args(_reset)
    extra_lines, extra_edits = _exif_edit_args(list(extra))
    try:
        with tempfile.TemporaryDirectory(prefix="jxltr_meta_", dir=TEMP_DIR) as _mt:
            if dkind == "jxl":
                _drop_exif_boxes(dst_path)
            plan = _ExifPlan(src_path, skind, dst_path, dkind, reset_edits + extra_edits,
                             _mt, name)
            plan.run_early()
            xmp = _xmp_copy_args(src_path, skind, _mt)
            by_name = [bool(xmp) and "-xmp:all" in xmp]
            if by_name[0]:
                _XMP_BY_NAME.add(os.path.normcase(str(dst_path)))

            def _copy_by_name(why):
                # Round 121's check M-1: the XMP ExifTool itself writes from
                # the source's (dev21's copy), when it refused the block or
                # cannot read it back; said in an INFO line, done once.
                logger.info(f"XMP copied by name ({why}) | {name}")
                r = _run_exiftool_argfile(
                    ["-overwrite_original", "-XMP=", "-tagsfromfile",
                     _exiftool_source(src_path, _mt), "-xmp:all", str(dst_path)],
                    timeout=EXIFTOOL_TIMEOUT)
                if r.returncode != 0:
                    raise RuntimeError(f"metadata copy failed (exiftool rc={r.returncode}): "
                                       f"{_stderr_tail(r.stderr or r.stdout)}")
                by_name[0] = True
                _XMP_BY_NAME.add(os.path.normcase(str(dst_path)))

            if xmp:
                r_copy = _run_exiftool_argfile(["-overwrite_original"] + xmp + [str(dst_path)],
                                               timeout=EXIFTOOL_TIMEOUT)
                if (r_copy.returncode != 0 and dkind == "jpeg" and "too large for JPEG segment"
                        in _without_paths(f"{r_copy.stderr or ''}\n{r_copy.stdout or ''}",
                                          str(src_path), str(dst_path))):
                    # An XMP over 64 KB fits no JPEG segment as one block:
                    # copied by name, which ExifTool splits into Extended XMP.
                    logger.info(f"XMP copied by name (larger than one JPEG segment holds) | "
                                f"{name}")
                    r_copy = _run_exiftool_argfile(
                        ["-overwrite_original", "-tagsfromfile",
                         _exiftool_source(src_path, _mt), "-xmp:all", str(dst_path)],
                        timeout=EXIFTOOL_TIMEOUT)
                    if r_copy.returncode != 0:
                        raise RuntimeError(
                            f"metadata copy failed (exiftool rc={r_copy.returncode}): "
                            f"{_stderr_tail(r_copy.stderr or r_copy.stdout)}")
                    by_name[0] = True
                    _XMP_BY_NAME.add(os.path.normcase(str(dst_path)))
                elif r_copy.returncode != 0:
                    _copy_by_name("ExifTool refused the block: "
                                  + _stderr_tail(r_copy.stderr or r_copy.stdout))
            try:
                strip = _copied_token_cleanup(skind, dst_path)
            except RuntimeError as e:
                if not xmp or by_name[0]:
                    raise
                _copy_by_name(f"the block copied cannot be read back: {e}")
                strip = _copied_token_cleanup(skind, dst_path)
            if before_final is not None:
                before_final()
            tail = list(final_lines()) if final_lines is not None else []

            def _last_command():
                # No output of this path holds an HDR gain map (#641): the
                # XMP that announces one must not describe a file that has
                # none. Nor a Motion Photo's video (rc8, L3).
                return (["-overwrite_original", "-api", _compress_api(dkind),
                         "-api", "NoMandatory=1"]
                        + _GAIN_MAP_XMP_REMOVAL + _MOTION_PHOTO_XMP_REMOVAL
                        + reset_lines + strip + extra_lines + tail
                        + plan.final_args() + [str(dst_path)])

            def _run_last():
                r = _run_exiftool_argfile(_last_command(), timeout=EXIFTOOL_TIMEOUT)
                if r.returncode != 0 and plan.refused(r):
                    r = _run_exiftool_argfile(_last_command(), timeout=EXIFTOOL_TIMEOUT)
                if r.returncode != 0:
                    raise RuntimeError(f"metadata write failed (exiftool rc={r.returncode}): "
                                       f"{_stderr_tail(r.stderr or r.stdout)}")
                return r

            r = _run_last()
            if plan.route == "tags":
                _EXIF_BY_TAG.add(os.path.normcase(str(dst_path)))
            skipped = (_xmp_edits_skipped(r, src_path, dst_path)
                       or _marks_not_written(_last_command(), dst_path))
            if xmp and skipped and not by_name[0]:
                # ExifTool reads such a packet without a word but will not
                # edit it ("[Minor] Duplicate XMP property": the whole XMP
                # write of the command is left out, exit 0): copied by name
                # instead -- the packet ExifTool writes itself, dev21's copy
                # -- and every XMP edit made again.
                logger.info(f"XMP copied by name (ExifTool would not edit the block: "
                            f"{skipped}) | {name}")
                r_copy = _run_exiftool_argfile(
                    ["-overwrite_original", "-XMP=", "-tagsfromfile",
                     _exiftool_source(src_path, _mt), "-xmp:all", str(dst_path)],
                    timeout=EXIFTOOL_TIMEOUT)
                if r_copy.returncode != 0:
                    raise RuntimeError(f"metadata copy failed (exiftool rc={r_copy.returncode}): "
                                       f"{_stderr_tail(r_copy.stderr or r_copy.stdout)}")
                _XMP_BY_NAME.add(os.path.normcase(str(dst_path)))
                strip = _copied_token_cleanup(skind, dst_path)
                if before_final is not None:
                    before_final()
                tail = list(final_lines()) if final_lines is not None else []
                r = _run_last()
                skipped = (_xmp_edits_skipped(r, src_path, dst_path)
                           or _marks_not_written(_last_command(), dst_path))
            if skipped:
                raise RuntimeError(f"metadata write failed: ExifTool left the XMP edits out "
                                   f"({skipped})")
            plan.check(dkind)
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"metadata copy failed: {e}") from e


def _xmp_edits_skipped(r, *paths) -> str:
    """ExifTool's warning when a write left the file's XMP out ('' if none):
    a "[Minor]" problem of the packet it would rewrite (a duplicated
    property) makes it skip the whole XMP write of that command, with exit
    0 and the other groups written; so do "Invalid XMP" and "Error parsing
    XMP" (round 121's check N-2: a packet of NULs or of text that is not
    XML). Judged without `paths` (A-1)."""
    text = _without_paths((getattr(r, "stderr", "") or "") + "\n"
                          + (getattr(r, "stdout", "") or ""),
                          *(str(p) for p in paths))
    for line in text.splitlines():
        if ((re.search(r"\[minor\]", line, re.IGNORECASE) and "XMP" in line)
                or re.search(r"Invalid XMP|Error parsing XMP|XMP format error", line,
                             re.IGNORECASE)):
            return line.strip().removeprefix("Warning:").strip()[:200]
    return ""


def _marks_not_written(command: list, dst_path: Path) -> str:
    """Round 121's check N-2: the dc:Relation marks the last command adds
    (`-XMP-dc:Relation+=<mark>`), read back from the output: '' when every
    one is there, else what is missing -- whatever ExifTool said or did not
    say (a warning not known to _xmp_edits_skipped). A read that fails
    raises (cannot tell = the file's error)."""
    added = [a[len("-XMP-dc:Relation+="):] for a in command
             if isinstance(a, str) and a.startswith("-XMP-dc:Relation+=")]
    if not added:
        return ""
    _creator, toks = _read_creator_and_relation(dst_path)
    have = {_argfile_safe(t) for t in toks}
    missing = [m for m in added if m not in have]
    if not missing:
        return ""
    return (f"{len(missing)} of the {len(added)} marks written are not in the file "
            f"(first: {missing[0][:60]})")


def _copied_token_cleanup(skind: str, dst_path: Path) -> list:
    """The lines that take the copied toolkit tokens out of an output's
    dc:Relation and the old ICC blob out of its CreatorTool (same logic as
    the TIFF decoder's cleanup_xmp_icc), read from the output after the XMP
    copy. A read that fails raises: the token would stay in the file."""
    content, _toks = _read_creator_and_relation(dst_path)
    # A JPEG/PNG also drops the TIFF tags a master carries for the
    # decoder (jxlphoto-tifftag: the IPTC and Photoshop blocks, a
    # scanner's private tags): only a JXL -> TIFF decode reads them, and
    # they are up to 8 KB of hex per tag in a file meant to be light.
    # An inherited pixel record (L2: the source's own, when the source is
    # an export) never rides into an output, in either direction.
    # Round 115: a JXL's integrity record names THAT codestream: never
    # into an export, and a JXL made here gets its own
    # (_write_converted_metadata). Nor is an export, or a JXL made from one, a
    # photo's only copy.
    _drop = (ICC_PROFILE_PREFIX, ORIENTATION_PREFIX, PIXSUM_PREFIX, CODESUM_PREFIX,
             _common.ONLY_PREFIX, _common.WAS_PREFIX)
    if skind == "jxl":
        # A-026: the record of a thumbnail page left out of the master
        # follows the jxlphoto-tifftag rule (a TIFF decode reads it).
        _drop += (TIFFTAG_PREFIX, DROPPEDPAGE_PREFIX)
        # Round 123: the mark of a master's tag box names that box, which
        # no export or copy made here carries. A stamp speaks of the master.
        _drop += (_common.TAGBOX_PREFIX, _common.STAMPED_PREFIX)
        # Round 123 (U-16): a PNG's chunks go back as chunks
        # (_restore_png_chunks), never as tokens into an export.
        _drop += _PNG_CHUNK_TOKEN_PREFIXES
        # Round 126: what the master left out of ITS source describes the
        # master; an export is not that source's archive.
        _drop += (LEFTOUT_PREFIX,)
    strip = ["-XMP-dc:Relation-=" + _argfile_safe(t)
             for t in dict.fromkeys(_toks)
             if t.startswith(_drop)]
    if "ICC:" in content:
        content = content.strip()
        # Blob is bounded: base64 chars only up to the next pipe or EOL,
        # so a trailing " | Real App" segment is never eaten.
        clean = re.sub(r'ICC:[A-Za-z0-9+/=]+(?=\s*(\||$))', '', content, flags=re.MULTILINE).strip()
        if 'ICC:' in clean and '|' not in content:
            # No pipe separators: the lookahead could not fire, but a
            # long base64 blob is unambiguous (real words are never
            # 64+ base64 chars).
            clean = re.sub(r'ICC:[A-Za-z0-9+/=]{64,}', '', clean).strip()
        clean = re.sub(r'\s*\|\s*$', '', clean).strip()   # trailing pipe
        clean = re.sub(r'^\s*\|\s*', '', clean).strip()   # leading pipe
        clean = re.sub(r'\s*\|\s*\|\s*', ' | ', clean)    # doubled pipe
        # When the blob was the WHOLE CreatorTool (the common case: an encoder
        # up to v2.18.x wrote a bare "ICC:<b64>" when the source had no
        # CreatorTool of its own) nothing is left: the empty value removes the
        # tag. Our own name in its place was a program that never made the
        # photo, and the metadata check of v2.31.3 made each such export an
        # error ("CreatorTool added").
        # _argfile_safe like every other CreatorTool write in the
        # toolkit: an argfile is one argument per LINE, so a
        # multi-line CreatorTool copied from another program would
        # split into several bogus arguments here.
        strip.append(f"-XMP-xmp:CreatorTool={_argfile_safe(clean)}")
    return strip


def _iptc_token_lines(src_path: Path, skind: str) -> list:
    """Round 121 (U-20): a JPEG's IPTC record (the IIM stream of its APP13
    "Photoshop 3.0" resource 0x0404) as the token the TIFF encoder writes,
    `jxlphoto-tifftag:33723:7:<hex>`: a JXL has no IPTC box, and the fill
    into the XMP (_iptc_fill_into_xmp) carries only the fields it knows. The
    decoder writes it back as a TIFF's IPTC tag; a JPEG/PNG export drops it
    (#646). [] for a PNG, a JPEG without IPTC, or one whose segments cannot
    be read (an INFO line: dev21 carried none either)."""
    if skind != "jpeg":
        return []
    try:
        segs = _common._jpeg_app_segments(str(src_path))
    except (_common._RawTiffError, OSError) as e:
        logger.info(f"IPTC block not carried (the JPEG's segments could not be read: {e}) | "
                    f"{Path(src_path).name}")
        return []
    head = b"Photoshop 3.0\x00"
    body = b"".join(p[len(head):] for m, p in segs if m == 0xED and p.startswith(head))
    iim = b"".join(pl for rid, pl in _common._irb_resources(body) if rid == 0x0404)
    return [f"-XMP-dc:Relation+={TIFFTAG_PREFIX}33723:7:{iim.hex()}"] if iim else []


def _icc_token_lines(src_path: Path, skind: str, write_path: Path) -> list:
    """Round 121 (U-25): the source's ICC profile, byte for byte, as the
    `jxlphoto-iccprofile` token, when cjxl did not keep it as a blob (a lossy
    encode turns most profiles -- sRGB, Display P3, Adobe RGB, a grey gamma
    -- into its own colour description): an export then gets the original
    profile back (_relabel_with_carried_icc), and so does a TIFF decode. []
    when the source has none, the JXL keeps the blob, or either cannot be
    read (an INFO line: dev21 carried none either)."""
    if skind not in ("jpeg", "png"):
        return []
    try:
        icc = _common._side_icc(skind, str(src_path), None, None, None)
    except (_common._RawTiffError, OSError, ValueError, zlib.error) as e:
        logger.info(f"ICC profile not carried (the source's could not be read: {e}) | "
                    f"{Path(src_path).name}")
        return []
    if not icc:
        return []
    fields = _header_fields(write_path)
    if not fields or fields.get("icc") is not False:
        return []
    return ["-XMP-dc:Relation+=" + _icc_profile_token(icc)]


def _write_converted_metadata(src_path: Path, write_path: Path,
                              distance=None, effort=None, name=None) -> None:
    """The metadata of a lossy JPEG/PNG -> JXL: the copy from the source with
    the provenance, origin and History lines in its LAST command (never into
    a jbrd container: the caller checks). RuntimeError when exiftool fails
    (#571).

    The History entry ends with the encode record (A-037, the owner's
    decision #24): "gen=1 | cjxl d=<distance> e=<effort>", the record the
    encoder writes, so the recompressor's guards see this generation. A
    fresh chain: the JPEG/PNG holds none (an origin of jpeg is counted apart,
    as one hidden generation).

    Round 115 (U-04): the JXL's integrity record (jxlphoto-codesum) rides
    with the provenance pair, from the codestream cjxl wrote (read here,
    before any write: ExifTool never changes those bytes).

    Round 121: the EXIF is the source's block as stored, the XMP one block
    (_copy_metadata); the IPTC record rides as a token (_iptc_token_lines),
    and the ICC profile when cjxl did not keep it (_icc_token_lines)."""
    codesum = _codesum_token(write_path)
    if codesum is None:
        raise RuntimeError("the JXL cjxl wrote could not be read back whole for its "
                           "integrity record")
    skind = _meta_kind(src_path)
    record = ("" if distance is None or effort is None
              else _append_encode_entry("", _effective_distance("cjxl", distance),
                                        effort)[0])   # round 125: as cjxl encodes it
    tokens = (["-XMP-dc:Relation+=" + codesum] + _iptc_token_lines(src_path, skind)
              + _icc_token_lines(src_path, skind, write_path)
              + _png_chunk_token_lines(src_path, skind)                # U-16
              + (_left := _leftout_token_lines(src_path)))            # round 126
    # Its original goes after this (ONLY_MARK) -- not where a gate keeps it for what the
    # JXL leaves out; and a copy made for delivery is never a photo's only one.
    if DELETE_SOURCE and not _left and not _image_xmp_mentions(
            src_path, DERIVED_XMP_PREFIX.encode("ascii")):
        tokens.append("-XMP-dc:Relation+=" + _common.ONLY_MARK)
    _copy_metadata(
        src_path, write_path,
        before_final=lambda: _iptc_fill_into_xmp(src_path, write_path),     # A-035
        final_lines=lambda: (
            _inherited_marker_removal_lines(write_path)
            + _provenance_marker_args(src_path)
            + _origin_marker_lines(src_path)
            + tokens
            + _history_args("converted", src_path, write_path, record=record,
                            codec="cjxl")),
        name=name)


_iptc_fill_args = _common._iptc_fill_args
_append_encode_entry = _common._append_encode_entry

# A 1x1 grey baseline JPEG (159 bytes): the carrier of a JPEG's IPTC segments
# when the JPEG's own name cannot be handed to exiftool (_jpeg_iptc_source).
_IPTC_CARRIER_JPEG = bytes.fromhex(
    "ffd8ffe000104a46494600010100000100010000ffdb004300100b0c0e0c0a100e0d0e12"
    "1110131828"
    "1a181616183123251d283a333d3c3933383740485c4e404457453738506d51575f626768"
    "673e4d71797064785c656763ffc0000b080001000101011100ffc4001400010000000000"
    "0000000000000000000001ffc40014100100000000000000000000000000000000ffda00"
    "08010100003f001fffd9")
_IRB_IPTC_ID = b"8BIM\x04\x04"


def _jpeg_iptc_segments(path: Path) -> list:
    """The APP13 "Photoshop 3.0" segments of a JPEG that hold an IPTC record
    (resource 0x0404), each as its full segment bytes; [] when there is none.
    Read from the header segments in Python, as _jpeg_gain_map reads its
    APP1/APP2 (a JPEG without IPTC costs no exiftool run). Raises
    RuntimeError/OSError when the file cannot be read as a JPEG."""
    with open(path, "rb") as f:
        segs = _jpeg_header_segments(f)
    return [b"\xff\xed" + struct.pack(">H", len(p) + 2) + p for m, p in segs
            if m == 0xED and p.startswith(b"Photoshop 3.0\x00") and _IRB_IPTC_ID in p]


def _iptc_fill_into_xmp(src_path: Path, write_path: Path) -> None:
    """A-035: the IPTC fields of a JPEG that its XMP does not hold, copied
    into the XMP of the lossy JXL (`write_path`) — the encoder's fill (#640,
    IPTC_TO_XMP_FILL in the common module): a JXL has no IPTC box, and the
    `-iptc:all` of _copy_metadata writes nothing into it. With
    --delete-source the caption, keywords and author used to go with the
    JPEG. Only for a JPEG that HAS an IPTC record; a command of its own
    (`-wm cg` is global to a call); the XMP already there always wins.

    A source whose name has a '%' cannot be the -tagsFromFile operand as it
    is (#550), and _exiftool_source's MIE dump turns non-Latin IPTC text into
    '?': such a source is handed over as a 1x1 JPEG in TEMP_DIR carrying
    only its IPTC segments, byte for byte. A failed command raises: the file
    is an error and --delete-source keeps the JPEG (#571). Never called for a
    jbrd archive (the caller's rule: no metadata is written into one)."""
    try:
        if not _is_jpeg_file(src_path):
            return
    except (OSError, RuntimeError):
        return                          # not this step's to judge: cjxl read it
    try:
        segs = _jpeg_iptc_segments(src_path)
    except (OSError, RuntimeError, struct.error) as e:
        # Cannot tell in Python whether it holds IPTC: exiftool reads the file
        # itself (one process). A '%' name cannot be handed to it, and no
        # carrier can be made of segments that could not be read: an error.
        if "%" in str(src_path):
            raise RuntimeError(f"could not read the JPEG's IPTC segments: {e}") from None
        segs = None
    if segs == []:
        return
    with tempfile.TemporaryDirectory(prefix="jxltr_iptc_", dir=TEMP_DIR) as _it:
        source = str(src_path)
        if "%" in source:
            source = os.path.join(_it, "iptc_source.jpg")
            Path(source).write_bytes(_IPTC_CARRIER_JPEG[:20] + b"".join(segs)
                                     + _IPTC_CARRIER_JPEG[20:])
        r = _run_exiftool_argfile(_iptc_fill_args(source, write_path),
                                  timeout=EXIFTOOL_TIMEOUT)
    if r.returncode != 0:
        raise RuntimeError(f"IPTC -> XMP copy failed (exiftool rc={r.returncode}): "
                           f"{_stderr_tail(r.stderr or r.stdout)}")


def _exif_tag_count(path: Path):
    """How many EXIF tags exiftool reads in `path`; None when it cannot read it."""
    r = _run_exiftool_argfile(["-j", "-EXIF:all", str(path)], timeout=EXIFTOOL_TIMEOUT)
    if r.returncode != 0 or not (r.stdout or "").strip():
        return None
    try:
        data = json.loads(r.stdout)
    except ValueError:
        return None
    entry = data[0] if data else {}
    return len([k for k in entry if k != "SourceFile"])


def _verify_exif_kept(src_path: Path, out_path: Path) -> None:
    """Fail closed after a tag-by-tag EXIF copy (round 121's fallback, once
    #639's retry): a source that has EXIF must leave an output that has some. An output that lost it all is `METADATA PARTIAL`, an
    error for the file, so --delete-source can never remove a JPEG whose EXIF
    did not arrive. Cannot read either file = cannot tell = error."""
    n_src = _exif_tag_count(src_path)
    n_out = _exif_tag_count(out_path)
    if n_src is None or n_out is None:
        raise _NPFailure(NP_UNEXPECTED,
                         "METADATA PARTIAL: could not check that the EXIF reached the JXL")
    if n_src and not n_out:
        raise _NPFailure(NP_UNEXPECTED,
                         f"METADATA PARTIAL: the JPEG's EXIF ({n_src} tags) did not reach the JXL")


def _with_makernote_hint(message: str, paths=()) -> str:
    """`message`, plus how to get such a JPEG into a JXL when the failure is
    the maker notes exiftool cannot parse: once they are in the output it
    refuses every write (#639). The lossless transcode writes no metadata.
    exiftool words it in several ways ("Maker notes could not be parsed",
    "Bad MakerNotes offset for ...", "Overlapping MakerNotes values"): any
    failure that names the maker notes gets the hint — judged without
    `paths` (A-1: a folder named "makernotes")."""
    if re.search(r"maker ?notes", _without_paths(message, *paths), re.IGNORECASE):
        return (message + " | its EXIF carries maker notes exiftool cannot parse; the "
                "lossy conversion cannot add its markers to it. --force-transcode "
                "(lossless, bit-exact) keeps the JPEG's EXIF as it is")
    return message


# --- Round 121: the EXIF and the XMP as stored ---------------------------------
# U-12, U-15, U-19, U-20, U-22 (the cross-review's C-1 to C-4c): the lossy
# JPEG/PNG -> JXL and the JXL -> JPEG/PNG exports copied the EXIF tag by tag
# (`-exif:all#`) and the XMP by name (`-xmp:all`). ExifTool's writer rebuilt
# the maker notes (a Nikon's ContrastCurve and preview gone), invented the
# tags it calls mandatory, rewrote rationals and XMP values (exif:FNumber
# 283/100 -> 2.83), moved Camera Raw's properties into another namespace and
# left out every namespace it does not know. Now the EXIF is the source's
# block AS STORED (read in Python, written with `-Exif<=`, the plan's M1) and
# the XMP its packet (`-XMP`, one block): measured with ExifTool 13.59, the
# block written in the output's LAST metadata command together with its XMP
# edits lands byte for byte in a JXL, a JPEG and a PNG -- and ExifTool, which
# lays a JXL's Exif box out again at any later write (round 120) and refuses
# every write after maker notes it cannot parse, never writes after it.
_drop_exif_boxes = _common._drop_exif_boxes
_header_fields = _common._header_fields
_icc_profile_token = _common._icc_profile_token


def _xmp_block_args(*a, **k): return _common._xmp_block_args(_G, *a, **k)


_exif_edits_of = _common._exif_edits_of
_exif_edit_args = _common._exif_edit_args
_INTEROP_CLEAR_ARGS = _common._INTEROP_CLEAR_ARGS
_EXIF_BLOCK_JPEG_MAX = _common._EXIF_BLOCK_JPEG_MAX
_XMP_STD_SIG = b"http://ns.adobe.com/xap/1.0/\x00"
_XMP_EXT_SIG = b"http://ns.adobe.com/xmp/extension/\x00"


def _source_exif_blob(src_path: Path, kind: str) -> tuple:
    """(block, why) of `src_path` ("jpeg", "png" or "jxl"): (bytes, None) =
    its EXIF block as stored (TIFF header first); (None, None) = it holds
    none; (None, why) = it cannot be read as stored (a segment or chunk the
    Python walk refuses, a Brotli box ExifTool could not open, content with
    no TIFF header) -- the caller then copies it tag by tag, as dev21 did:
    never "no EXIF". A file that cannot be opened raises RuntimeError."""
    try:
        blob = _common._exif_blob_of(_G, str(src_path), kind)
    except OSError as e:
        raise RuntimeError(f"the source's EXIF could not be read ({e})") from e
    except _common._RawTiffError as e:
        return None, f"its EXIF could not be read as stored: {e}"
    if not blob:
        return None, None
    if blob[:2] not in (b"II", b"MM"):
        return None, "its EXIF holds no TIFF header"
    return bytes(blob), None


def _exif_tag_copy_args(src_path: Path, tmp_dir) -> list:
    """The old EXIF copy, tag by tag (dev21's _copy_metadata), now the
    fallback only: the values, not their printed form (#684), the byte order,
    the "unsafe" tags by name (#637, A-031). Its command carries `-api
    NoMandatory=1` (round 121: no invented tag)."""
    return (["-tagsfromfile", _exiftool_source(src_path, tmp_dir),
             "-exif:all#", "-ExifByteOrder<ExifByteOrder"]
            + [f"-{t}" for t in _EXIF_UNSAFE_TAGS])


class _ExifPlan:
    """How one output gets its EXIF (round 121), decided before its metadata
    commands run:
    - "none": the source holds no EXIF; `edits` (ExifTool arguments) run in
      the last command as before;
    - "block": the source's block, the edits made on it in Python
      (_exif_block_edited: append only, every byte of it where it was), is
      the `-Exif<=` of the last command; `expect` is what the output must
      hold after it (read back);
    - "early": an edit _exif_edits_of does not know, or a block that cannot
      be edited: the block is written first (`early`), ExifTool's edits ride
      in the last command (an INFO line);
    - "tags": the block cannot be used (cannot be read as stored, too large
      for one JPEG segment, refused by ExifTool): the old tag copy with the
      edits after it, in the last command (an INFO line), and the output is
      checked to hold EXIF (_verify_exif_kept)."""

    def __init__(self, src_path, src_kind, dst_path, dst_kind, edits, tmp_dir, name):
        self.src, self.dst, self.tmp, self.name = Path(src_path), Path(dst_path), tmp_dir, name
        self.edits = list(edits)
        self.expect = None
        self.early = None
        blob, why = _source_exif_blob(self.src, src_kind)
        if blob is None and why is None:
            self.route = "none"
            return
        if blob is not None and dst_kind == "jpeg" and len(blob) > _EXIF_BLOCK_JPEG_MAX:
            why = (f"its EXIF block ({len(blob)} bytes) is larger than one JPEG segment "
                   f"holds ({_EXIF_BLOCK_JPEG_MAX})")
        if why:
            self._tags(why)
            return
        known, other = _exif_edits_of(self.edits + [str(self.dst)])
        if not other and known:
            try:
                blob = _common._exif_block_edited(blob, **known)
            except _common._RawTiffError as e:
                other = [f"its directories could not be edited: {e}"]
        if other:
            self.route = "early"
            self.early = (["-overwrite_original", "-api", _compress_api(dst_kind),
                           "-api", "NoMandatory=1", self._block_arg(blob), str(self.dst)])
            logger.info(f"EXIF edited by ExifTool after the block ({len(other)} edit(s) not "
                        f"made on the block itself) | {name}")
            return
        self.route = "block"
        self.expect = blob
        self._arg = self._block_arg(blob)

    def _block_arg(self, blob):
        # A fixed name in the run's temp folder: ExifTool expands a '%' in a
        # `<=` name (#550), and that folder never holds one (JP-22).
        path = Path(self.tmp) / "src.exif.bin"
        path.write_bytes(blob)
        return f"-Exif<={path}"

    def _tags(self, why):
        self.route = "tags"
        self.expect = None
        logger.info(f"EXIF copied tag by tag ({why}) | {self.name}")

    def final_args(self) -> list:
        """The EXIF part of the output's last metadata command (its options
        `-api Compress=<_compress_api> -api NoMandatory=1` are the caller's)."""
        if self.route == "block":
            return [self._arg]
        if self.route == "tags":
            return _exif_tag_copy_args(self.src, self.tmp) + self.edits
        return list(self.edits)

    def run_early(self):
        """The block of the "early" route, before every other write; a block
        ExifTool refuses turns this plan into the tag copy."""
        if self.route != "early":
            return
        r = _run_exiftool_argfile(self.early, timeout=EXIFTOOL_TIMEOUT)
        if r.returncode != 0:
            self._tags(f"ExifTool refused the block: {_stderr_tail(r.stderr or r.stdout)}")

    def refused(self, r) -> bool:
        """After the last command failed: was the block in it? Then the plan
        turns into the tag copy (the caller runs the command again once)."""
        if self.route != "block":
            return False
        self._tags(f"ExifTool refused the block: {_stderr_tail(r.stderr or r.stdout)}")
        return True

    def check(self, kind):
        """After the last command: the block read back from the output is the
        one written (route "block"), or the output holds EXIF when the source
        did (route "tags"). Raises RuntimeError: the file's error."""
        if self.route == "block":
            try:
                got = _common._exif_blob_of(_G, str(self.dst), kind)
            except (_common._RawTiffError, OSError) as e:
                raise _NPFailure(NP_UNEXPECTED, f"METADATA PARTIAL: the output's EXIF could not be read "
                                   f"back ({e})") from None
            if got != self.expect:
                raise _NPFailure(NP_UNEXPECTED, "METADATA PARTIAL: the EXIF block did not reach the "
                                   "output as written")
        elif self.route == "tags":
            _verify_exif_kept(self.src, self.dst)


def _jpeg_xmp_merged(path: Path):
    """The XMP of a JPEG whose packet has an extension (Adobe's Extended XMP:
    APP1 "http://ns.adobe.com/xmp/extension/" segments, the GUID = the MD5 of
    the extension, xmpNote:HasExtendedXMP in the main packet), as ONE packet
    for a JXL, which holds the whole XMP in one box: the main packet as
    stored, its HasExtendedXMP taken out (the fields it pointed to are now
    here; _STRUCTURE_KEYS) and the extension's rdf:Description elements put
    in its rdf:RDF, byte for byte. None when the JPEG has no extension.
    RuntimeError when it has one that cannot be put together (chunks
    missing, another MD5, a prefix the extension declares outside its
    rdf:Description elements): the caller copies the XMP by name then, as
    dev21 did. Measured (ExifTool 13.59): the `-XMP` block of such a JPEG is
    its main packet only (a Pixel's HDR+ maker note, 84 800 bytes, was left
    out), `-xmp:all` carried it but renamed hdrgm:Version crs:Version."""
    segs = _common._jpeg_app_segments(path)
    main = next((p[len(_XMP_STD_SIG):] for m, p in segs
                 if m == 0xE1 and p.startswith(_XMP_STD_SIG)), None)
    ext = [p[len(_XMP_EXT_SIG):] for m, p in segs if m == 0xE1 and p.startswith(_XMP_EXT_SIG)]
    if not ext:
        return None
    if main is None:
        raise RuntimeError("extended XMP without its main packet")
    guid = re.search(rb"HasExtendedXMP(?:\s*=\s*[\"']|>)\s*([0-9A-Fa-f]{32})", main)
    if not guid:
        raise RuntimeError("extended XMP whose main packet does not name it")
    guid = guid.group(1).upper()
    full = None
    have = set()
    for p in ext:
        if len(p) < 40 or p[:32].upper() != guid:
            continue
        total, offset = struct.unpack(">II", p[32:40])
        if full is None:
            full = bytearray(total)
        if len(full) != total or offset + len(p) - 40 > total:
            raise RuntimeError("extended XMP chunks of another length")
        full[offset:offset + len(p) - 40] = p[40:]
        have.update(range(offset, offset + len(p) - 40))
    if full is None or len(have) != len(full):
        raise RuntimeError("extended XMP with chunks missing")
    if hashlib.md5(bytes(full)).hexdigest().upper().encode() != guid:
        raise RuntimeError("extended XMP whose MD5 is not its GUID")
    m_rdf = re.search(rb"<rdf:RDF\b[^>]*>(.*)</rdf:RDF\s*>", bytes(full), re.S)
    if not m_rdf:
        raise RuntimeError("extended XMP without rdf:RDF")
    body = m_rdf.group(1)
    # Every prefix the moved elements use must be declared inside them (an
    # Adobe toolkit declares each on its rdf:Description); else no merge.
    used = set(re.findall(rb"<\s*/?\s*([A-Za-z_][\w.-]*):", body))
    used |= set(re.findall(rb"\s([A-Za-z_][\w.-]*):[\w.-]+\s*=", body))
    declared = set(re.findall(rb"xmlns:([A-Za-z_][\w.-]*)\s*=", body))
    if used - declared - {b"rdf", b"xml", b"xmlns"}:
        raise RuntimeError("extended XMP whose prefixes are declared outside its "
                           "rdf:Description elements")
    end = main.rfind(b"</rdf:RDF>")
    if end < 0:
        raise RuntimeError("an XMP packet without </rdf:RDF>")
    merged = main[:end] + body + main[end:]
    merged = re.sub(rb"\s+xmpNote:HasExtendedXMP\s*=\s*[\"'][0-9A-Fa-f]{32}[\"']", b"",
                    merged)
    merged = re.sub(rb"<xmpNote:HasExtendedXMP>\s*[0-9A-Fa-f]{32}\s*</xmpNote:HasExtendedXMP>",
                    b"", merged)
    return merged


def _xmp_would_go_by_name(src_path: Path) -> bool:
    """Whether _copy_metadata copies this source's XMP BY NAME (_XMP_BY_NAME)
    rather than as one block, asked for an output a run finds already there
    (N-6 of round 124's check: only the run that wrote it knew, and the next
    run called its XMP differences unexpected). The same tests on a probe:
    the source's XMP block copied into an .xmp file of the run's temp folder
    and edited once -- a block ExifTool refuses, cannot be put together (a
    JPEG's Extended XMP) or will not edit ("[minor] Duplicate XMP property",
    Canon DPP) goes by name. Any failure of the probe itself is False (the
    differences stay unexpected: the source is kept all the same)."""
    try:
        with tempfile.TemporaryDirectory(prefix="jxltr_xmpprobe_", dir=TEMP_DIR) as tmp:
            kind = _meta_kind(src_path)
            if kind == "jpeg":
                try:
                    merged = _jpeg_xmp_merged(src_path)
                except (RuntimeError, _common._RawTiffError, OSError, struct.error):
                    return True
                if merged is not None:
                    (Path(tmp) / "src.xmp").write_bytes(merged)
                    xmp = [f"-XMP<={Path(tmp) / 'src.xmp'}"]
                else:
                    xmp = _xmp_block_args(src_path, tmp)
            else:
                xmp = _xmp_block_args(src_path, tmp)
            if not xmp:
                return False
            probe = Path(tmp) / "probe.xmp"
            r = _run_exiftool_argfile(["-o", str(probe)] + xmp, timeout=EXIFTOOL_TIMEOUT)
            if not probe.exists():
                return False                       # no XMP to copy at all
            if r.returncode != 0:
                return True
            r = _run_exiftool_argfile(["-overwrite_original", "-XMP-dc:Relation+=probe",
                                       str(probe)], timeout=EXIFTOOL_TIMEOUT)
            return bool(r.returncode != 0 or _xmp_edits_skipped(r, src_path, probe))
    except Exception:
        return False


def _xmp_copy_args(src_path: Path, src_kind: str, tmp_dir) -> list:
    """The exiftool arguments that copy the source's XMP into an output as
    ONE block (round 121, U-15): its packet as stored, ExifTool adding only
    the xpacket wrapper (measured); a JPEG's Extended XMP put together with
    it for a JXL (_jpeg_xmp_merged). A '%' in the source's name goes through
    a file of the packet (_xmp_block_args, #550). A JPEG whose extension
    cannot be put together keeps dev21's copy by name (an INFO line)."""
    if src_kind == "jpeg":
        try:
            merged = _jpeg_xmp_merged(src_path)
        except (RuntimeError, _common._RawTiffError, OSError, struct.error) as e:
            logger.info(f"XMP copied by name (its Extended XMP could not be put together: "
                        f"{e}) | {src_path.name}")
            return ["-tagsfromfile", _exiftool_source(src_path, tmp_dir), "-xmp:all"]
        if merged is not None:
            path = Path(tmp_dir) / "src.xmp"
            path.write_bytes(merged)
            return [f"-XMP<={path}"]
    return _xmp_block_args(src_path, tmp_dir)


# --------------------------------------------─
# USER SETTINGS - TRANSCODE MODE CONFIGURATION
# --------------------------------------------─

# Mode 1 folders
CONVERTED_JXL_FOLDER = "converted_jxl"
RECOVERED_JPEG_FOLDER = "recovered_jpeg"

# Mode 5 (sibling)
JXL_SIBLING_FOLDER = "JXL_jpeg"
JPEG_SIBLING_FOLDER = "JPEG_recovered"

# Mode 4 (suffix replacement)
JPEG_SUFFIX_TO_REPLACE = "JPEG"
JXL_SUFFIX_REPLACE = "JXL"
JXL_SUFFIX_TO_REPLACE = "JXL"
JPEG_SUFFIX_REPLACE_DEC = "JPEG_recovered"

# Modes 6/7 (EXPORT marker)
EXPORT_MARKER = "_EXPORT"
EXPORT_JXL_FOLDER = "JXL_jpeg"
EXPORT_JPEG_FOLDER = "JPEG_recovered"
EXPORT_JPEG_SUBFOLDER = ""

# --------------------------------------------─
# USER SETTINGS - CONVERT MODE CONFIGURATION
# --------------------------------------------─

CONVERT_OUTPUT_FOLDER = ""
# [Convert path, modes 1 and 3] The output subfolder's name. "" (default) =
# the direction's own folder, the transcode path's: CONVERTED_JXL_FOLDER for a
# JXL written, RECOVERED_JPEG_FOLDER for a JPEG/PNG written. --output-name
# overrides it for one run.
CONVERT_OUTPUT_SUFFIX = ""
# [Convert mode 2] Folder suffix used ONLY when the user explicitly opts in
# (non-empty here or via --output-suffix). Default "" = flat output to the
# input root, matching the transcode path and the README mode-2 tables.
# (A non-empty default used to split a single auto-mode run into two
# different layouts: transcode outputs flat, convert outputs in
# <folder>_converted/.)

# Container flag for lossy JXL encoding
# True = adds --container=1 for IrfanView EXIF compatibility
# Required for lossy (d>0) to allow exiftool to inject metadata
FORCE_CONTAINER_FOR_LOSSY = True

# --------------------------------------------─
# GLOBAL SETUP
# --------------------------------------------─

# ─────────────────────────────────────────────
# SCRIPT SETTINGS OVERLAY (JXLPHOTO_SETTINGS)
# ─────────────────────────────────────────────
# The settings above can also be changed WITHOUT editing this file, in a JSON
# file the wrapper writes (Settings -> Script settings):
#     {"jxl_tiff_encoder": {"EXPLORER_THUMBNAIL_SIZE": 512}, ...}
# Where: the path in the JXLPHOTO_SETTINGS environment variable (set but
# empty = no overlay), else .jxl_script_settings.json next to the scripts (a
# portable install), else in the home folder (%USERPROFILE% on Windows).
# Only the names in _OVERLAY_SETTINGS are taken, each checked against its
# type and range; the safety settings (deletion, confirmations, guards,
# verification thresholds, overwrite, the encoder's copy of the original
# ICC) never are. A value it takes IS this
# script's setting for the run (the per-run reset restores it), and every
# run's log names the file and the settings it changed.
_SETTINGS_OVERLAY_FILE = ".jxl_script_settings.json"
_SETTINGS_OVERLAY_ENV = "JXLPHOTO_SETTINGS"
_OVERLAY_SAFETY_SETTINGS = frozenset({
    "DELETE_SOURCE", "DELETE_CONFIRM", "DELETE_SKIPPED", "DELETE_SOURCE_REQUIRE_MD5",
    "STORE_MD5", "OVERWRITE_GUARD", "UNDATED_OTHER_SCENE", "NEW_EXPORT", "VERIFY_ROUNDTRIP",
    "VERIFY_LOSSY_MIN_MEAN_RATIO",
    "VERIFY_LOSSY_MIN_PSNR", "ALLOW_INCOMPLETE_GROUPS", "PROVENANCE_CHECK",
    "ADOPT_SCAN", "ADOPT_MIN_PSNR", "MASTER_MAX_DISTANCE", "OVERWRITE", "STRIP_METADATA",
    "AUTO_REPAIR_JBRD", "EMBED_ICC_IN_JXL",
    # The recompressor's guards against a lossy re-encode (the owner's
    # decision #15, 2.31.1-dev11): chosen per run or in the script, never by
    # the overlay.
    "ON_UNKNOWN", "ON_REGENERATION", "JBRD_POLICY", "KEEP_SMALLER"})


def _settings_overlay_path(*a, **k): return _common._settings_overlay_path(_G, *a, **k)


_settings_overlay_section = _common._settings_overlay_section


_overlay_value = _common._overlay_value


def _apply_settings_overlay(*a, **k): return _common._apply_settings_overlay(_G, *a, **k)


def _log_settings_overlay(*a, **k): return _common._log_settings_overlay(_G, *a, **k)

# What the overlay may change in this script: name -> (kind, ...) checked by
# _overlay_value. A setting that is not here keeps the script's value.
_OVERLAY_SETTINGS = {
    "PNG_DEFAULT_BIT_DEPTH": ("choice", 8, 16),
    "JPEG_DEFAULT_QUALITY": ("int", 1, 100),
    "CJXL_EFFORT": ("int", 1, 10),
    "CJXL_BUFFERING": ("choice", None, 0, 1, 2, 3),
    "COMPRESS_METADATA_BOXES": ("bool",),
    "JPEG_ORIENTATION": ("choice", "original", "upright"),
    "CODEC_TIMEOUT": ("int", 1, None),
    "EXIFTOOL_TIMEOUT": ("int", 1, None),
    "EXIFTOOL_STAY_OPEN": ("bool",),
    "EXIFTOOL_BATCH_STALL": ("int", 1, None),
    "EXIFTOOL_BATCH_TIMEOUT": ("int", 1, None),
    "TEMP_DIR": ("path?",),
    "TEMP2_DIR": ("path?",),
    "VERIFY_STAGING_COPY": ("bool",),
    "CONVERTED_JXL_FOLDER": ("name",),
    "RECOVERED_JPEG_FOLDER": ("name",),
    "JXL_SIBLING_FOLDER": ("name",),
    "JPEG_SIBLING_FOLDER": ("name",),
    "JPEG_SUFFIX_TO_REPLACE": ("name",),
    "JXL_SUFFIX_REPLACE": ("name",),
    "JXL_SUFFIX_TO_REPLACE": ("name",),
    "JPEG_SUFFIX_REPLACE_DEC": ("name",),
    "EXPORT_MARKER": ("name",),
    "EXPORT_JXL_FOLDER": ("name",),
    "EXPORT_JPEG_FOLDER": ("name",),
    "EXPORT_JPEG_SUBFOLDER": ("name?",),
    "CONVERT_OUTPUT_FOLDER": ("name?",),
    "CONVERT_OUTPUT_SUFFIX": ("name?",),
    "FORCE_CONTAINER_FOR_LOSSY": ("bool",),
}
# Settings computed from another one: they follow it (see _apply_settings_overlay).
_OVERLAY_DERIVED = {"EXIFTOOL_TIMEOUT": "CODEC_TIMEOUT"}
_SETTINGS_OVERLAY = _apply_settings_overlay(globals(), "jxl_jpeg_transcoder", _OVERLAY_SETTINGS,
                                            _OVERLAY_DERIVED)

SCRIPT_DIR = Path(__file__).parent
# JXLPHOTO_LOG_DIR (environment variable) moves the log folders elsewhere —
# the test suite and the real-photo battery set it so their runs never
# land in Logs\ next to the scripts.
LOG_DIR = (Path(os.environ["JXLPHOTO_LOG_DIR"]) if os.environ.get("JXLPHOTO_LOG_DIR")
           else SCRIPT_DIR / "Logs") / Path(__file__).stem
# Module-level logger (same pattern as the other scripts): resolvers must be
# safe to call before setup_logger() (tests, isolated imports).
_LOGGER_NAME = "jxl_jpeg_transcoder"   # setup_logger (jxl_photo_common) reads it
_LOG_SAVED_LABEL = "Log"           # its last line: "Log: <file>" (the others: "Log saved to")
logger = logging.getLogger(_LOGGER_NAME)
counter_lock = threading.Lock()
_md5_db_lock = threading.Lock()
_counter = {"done": 0, "total": 0}
# What the deletion actually did. Module-level because the delete gate lives in
# process_group while main() owns the summary — without this the most
# destructive thing the tool does never reached emit_summary_json.
_delete_stats = {"deleted": 0, "deleted_archived": 0, "kept": 0}

# Sources (str paths) whose decode this run succeeded from an AUTO_REPAIR_JBRD
# copy, not from the JXL itself. The delete gate reads it to fail closed: that
# run never proved THIS JXL can recover the original JPEG. Workers only add;
# the gate runs after every future has completed.
_auto_repaired = set()

# --resize-*/--sharpen runtime state, reset at the top of main() (the test
# suite runs several commands in one process). Only the JXL -> JPEG/PNG decode
# direction honors them; the encode direction ignores them with a warning.
RESIZE_MODE = None           # "long" / "short" / "percent" / None
RESIZE_VALUE = None
ALLOW_UPSCALE = False
SHARPEN = "none"             # none / screen / print
LABEL_QUALITY = None         # JPEG quality in the label (/q<N>): JPEG derivatives only
LABEL_BITS = None            # a TYPED --bit-depth of a PNG run, for the planning's label
SHARPEN_SIGMA = None         # expert overrides (deliberately OUTSIDE the label)
SHARPEN_GAIN = None
SHARPEN_THRESHOLD = None
# --icc-profile/--to-srgb asked for (a colour conversion of the JXL decode):
# its outputs are derivatives too (_derivative_output, #691).
_COLOUR_DERIVATIVE = False
# The owner's decision #25 (2.31.1-dev10): no --bit-depth typed, a PNG takes
# the master's depth — 8 bits for an 8-bit master, PNG_DEFAULT_BIT_DEPTH (the
# ceiling) for the others (_png_output_depth). Run state, reset in main().
_PNG_DEPTH_FROM_MASTER = False
# The encoder's DEPTH_XMP_PREFIX: the bit depth of the TIFF a master was made of.
DEPTH_PREFIX = "jxlphoto-depth:"
# Written into dc:Relation on every resized/sharpened output: it marks the file
# as a DERIVATIVE — never an archive of its source.
DERIVED_XMP_PREFIX = "jxlphoto-derived:"
# The encoder's THUMB_XMP_FLAG: the JXL is the THUMBNAIL page of a split TIFF
# (the reduced preview it carried). A derivative is never made of one (#555).
THUMB_FLAG = "jxlphoto-thumb"
PAGE_PREFIX = _common.PAGE_PREFIX
_CAMERA_THUMB_MAX_SIDE = _common._CAMERA_THUMB_MAX_SIDE


_magick_out_path = _common._magick_out_path


_is_camera_thumbnail_page = _common._is_camera_thumbnail_page
_is_mask_page = _common._is_mask_page


# Final paths (normcase) whose existing jxlphoto-derived label names another
# recipe: the skip logic must re-derive them instead of keeping them.
_FORCE_REDERIVE = set()

# Machine-readable run summary for the jxl_photo.py wrapper.
#
# A manifest run spawns one child PER ENTRY, each writing its own log file, so
# the wrapper had no way to total a multi-entry run: the user saw only the last
# entry's "Done:" line and had to open N logs to find out whether anything
# failed. The wrapper consumes this line and does NOT print it.
#
# Unlike the encoder/decoder, this script's counters live inside the cmd_*
# functions, which only return (errors, cancelled). Rather than change three
# return signatures, each cmd_* records its totals here and main() emits once.
SUMMARY_PREFIX = _common.SUMMARY_PREFIX
SUMMARY_MAX_FAILURES = 200

_run_summary = {"ok": 0, "overwritten": 0, "skipped": 0, "errors": 0,
                "dry_run": False, "extras": {}, "failures": [], "log": ""}
# The edited exports an --overwrite run replaced (L2, Q1): their paths, said
# again at the end of the run (_log_edited_replaced). Run state.
_EDITED_REPLACED = []
# An auto run's JPEG archives whose recovered JPEG is already there under
# another JPEG extension (A-051): normcase(jxl) -> that file, the decode's
# output. Filled by cmd_auto, read by _process_file_group. Run state.
_AUTO_OUTPUT_OVERRIDE = {}
# A-058's proof by content (2.31.1-dev13, R8c): (the twin, the other source,
# the archive's place, each with its size and date, and its checksums.md5's)
# -> proven (_is_recovered_copy). Run state (main() clears it); the wizard
# plans without main(), and redraws its count from it.
_RECOVERED_TWIN_PROOFS = {}
# Seconds between two progress lines of that proof (_drop_recovered_twins).
_TWIN_PROOF_TICK_S = 10.0
# The wizard's plan (jxl_photo.py: its file count and collision walk) runs
# that proof in process with this script's logger off, so the lines above
# never show there (R8c-S2): while it plans it puts a callable here, called
# (kind, folder, i, n) before the first candidate (i = 0) and after each one,
# and draws its own progress line. None everywhere else — a run, a dry run, a
# serve job: nothing new in their logs or on their stdout.
_TWIN_PROOF_PROGRESS = None


def record_summary(*, ok=0, overwritten=0, skipped=0, errors=0, log_file="",
                   extras=None, failures=None, dry_run=False):
    """Store this command's totals for main() to emit. Overwrites, not adds:
    exactly one cmd_* runs per invocation."""
    _run_summary.update({
        "ok": ok, "overwritten": overwritten, "skipped": skipped,
        "errors": errors, "dry_run": dry_run,
        "extras": {k: v for k, v in (extras or {}).items() if v},
        "failures": list(failures or []),
        "log": str(log_file),
    })


def _log_failure_recap(*a, **k): return _common._log_failure_recap(_G, *a, **k)


def emit_summary_json(enabled):
    """Print one JSON line the wrapper can aggregate. Without the flag the
    failed files are named once more at the end of the log
    (_log_failure_recap). The edited exports an --overwrite replaced are
    named again either way (_log_edited_replaced)."""
    _log_edited_replaced("exports")
    _log_codesum_none()
    _log_metadata_summary()
    # Round 126: the list of every source that is not a perfect output.
    _np = _finish_not_perfect(_run_summary["failures"], dry_run=_run_summary["dry_run"],
                              summary=enabled)
    if not enabled:
        _log_failure_recap(_run_summary["failures"])
        _common._links_end(_G)
        return
    _links = _common._links_end(_G)
    failures = _run_summary["failures"]
    payload = dict(_run_summary)
    payload["script"] = Path(__file__).stem
    payload.update(_metadata_summary_keys())
    payload.update(_np)
    payload.update(_links)
    payload["failures"] = [{"file": f, "reason": r} for f, r in failures[:SUMMARY_MAX_FAILURES]]
    payload["failures_truncated"] = len(failures) > SUMMARY_MAX_FAILURES
    try:
        # Straight to stdout, not through the logger: the timestamp prefix and
        # the log file copy would both be noise.
        print(SUMMARY_PREFIX + json.dumps(payload, ensure_ascii=False), flush=True)
    except Exception:
        pass  # a summary line must never take down a finished run


def setup_logger(*a, **k): return _common.setup_logger(_G, *a, **k)


_utf8_console = _common._utf8_console


_rejected_log_lock = threading.Lock()


def _log_rejected_file(*a, **k): return _common._log_rejected_file(_G, *a, **k)


def next_count(*a, **k): return _common.next_count(_G, *a, **k)

# --------------------------------------------─
# MD5 UTILITIES (Transcode only)
# --------------------------------------------─

md5_of_file = _common.md5_of_file

CHECKSUMS_FILENAME = "checksums.md5"

_MD5_LOCK_TIMEOUT_S = 30.0
_MD5_LOCK_STALE_S = 120.0
_MD5_LOCK_RELEASE_S = 5.0
# A lock file younger than this is never opened by a waiter: a writer holds
# it for one append (milliseconds), and an open handle of a waiter delays the
# holder's delete.
_MD5_LOCK_SUSPECT_S = 1.0
# The byte of the lock file its holder keeps locked (far from the marker at
# its start, which stays readable).
_MD5_LOCK_BYTE = 1 << 20
_MD5_LOCK_MAGIC = b"jxlphoto-lock 2 "
# An EMPTY lock whose byte is free and older than this is taken over in
# place (review 261128, S2, the owner's yes): a writer of this version holds
# its byte within microseconds of the create and for at most 2 s without it
# (and fails closed if it lost the lock meanwhile), so such a lock is a
# writer's killed before its marker — or an older version's writer stuck for
# more than 10 s inside one append (normally half a millisecond). Must stay
# well above the creator's 2 s and below _MD5_LOCK_TIMEOUT_S, so no waiter
# drops its line. Internal, not a setting.
_MD5_LOCK_EMPTY_S = 10.0


def _lock_byte_taken(fd: int, seconds: float = 0.0) -> bool:
    """Take the lock byte of the open lock file `fd` (Windows: a byte-range
    lock belongs to this handle and ends with it — when it is closed or its
    process dies, however it dies). False when another handle holds it, or
    where there is no such lock (not Windows, a file system without them)."""
    if os.name != "nt":
        return False
    import msvcrt
    deadline = time.monotonic() + seconds
    while True:
        try:
            os.lseek(fd, _MD5_LOCK_BYTE, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.01)


def _lock_file_text(lock_path: Path):
    """The first bytes of the lock file; None when it cannot be read now
    ("cannot tell"); b"" when it is gone or empty."""
    try:
        fd = os.open(lock_path, os.O_RDONLY | getattr(os, "O_BINARY", 0))
    except FileNotFoundError:
        return b""
    except OSError:
        return None
    try:
        return os.read(fd, 128)
    except OSError:
        return None
    finally:
        os.close(fd)


def _take_over_abandoned_lock(lock_path: Path, age: float):
    """The open lock file (an fd whose lock byte this thread holds) when the
    existing lock was abandoned, else None (#769). Abandoned: nobody holds its
    lock byte, and it carries this version's marker (its writer died, or
    closed it and has not deleted it yet — it writes nothing more either way),
    or it is EMPTY and older than _MD5_LOCK_EMPTY_S (a writer killed before
    its marker), or it is older than _MD5_LOCK_STALE_S (an older version's,
    which holds no byte). Taken over IN PLACE — never deleted and created
    again: two waiters that both judged it abandoned could delete each
    other's new lock."""
    if os.name != "nt" or age <= _MD5_LOCK_SUSPECT_S:
        return None
    try:
        fd = os.open(lock_path, os.O_RDWR | getattr(os, "O_BINARY", 0))
    except OSError:
        return None
    try:
        if _lock_byte_taken(fd):
            os.lseek(fd, 0, os.SEEK_SET)
            head = os.read(fd, len(_MD5_LOCK_MAGIC))
            if (head == _MD5_LOCK_MAGIC or age > _MD5_LOCK_STALE_S
                    or (head == b"" and age > _MD5_LOCK_EMPTY_S)):
                return fd
    except OSError:
        pass
    os.close(fd)
    return None


def _release_checksum_lock(lock_path: Path, marker: bytes = None) -> None:
    """Remove the lock file, retrying a refused delete (#612).

    Windows refuses a delete while another program (an antivirus scanning
    the file it just saw created) holds it open. The one-shot unlink this
    replaces swallowed that error: the lock outlived its writer, every other
    worker of the folder waited the whole timeout and dropped its provenance
    line (fail closed — the JPEGs were kept, twelve at once in the real-photo
    battery of 2026-11-05) until the lock was old enough to be reclaimed.

    With `marker` (the text this holder wrote into the lock), the file is
    removed only while it still carries it (#769): a lock another writer took
    over meanwhile is that writer's."""
    deadline = time.monotonic() + _MD5_LOCK_RELEASE_S
    while True:
        try:
            if marker is not None:
                text = _lock_file_text(lock_path)
                if text is not None and text != marker:
                    return                      # gone, or another writer's now
                if text is None:
                    raise PermissionError(13, "the lock file cannot be read", str(lock_path))
            os.unlink(lock_path)
            return
        except FileNotFoundError:
            return
        except OSError as e:
            if time.monotonic() >= deadline:
                logger.warning(f"Could not remove {lock_path} ({e}) — other writers of "
                               f"this folder wait until it is {_MD5_LOCK_STALE_S:.0f}s old")
                return
            time.sleep(0.05)


def _ends_without_newline(path: Path) -> bool:
    """Does this file end in the middle of a line? (missing or empty: no)"""
    try:
        with open(path, "rb") as f:
            f.seek(-1, os.SEEK_END)
            return f.read(1) != b"\n"
    except OSError:
        return False


def _lines_without(db_path: Path, names, again=None) -> list:
    """Write checksums.md5 again without the lines of these names (through a
    temp file: the old one or the new one, never half) and return them. The
    caller holds the lock. Nothing left: the file goes. `again(those lines)`: the
    text that goes back in, in the same step."""
    try:
        raw = db_path.read_bytes()
    except FileNotFoundError:
        return []
    kept, out = [], []
    for line in raw.splitlines(keepends=True):
        text = line.decode("utf-8", "replace").lstrip("\ufeff").strip()
        parts = text.split(None, 1)
        mine = (not text.startswith("#") and len(parts) == 2
                and parts[1].lstrip("*").strip() in names)
        (out if mine else kept).append(text if mine else line)
    if not out:
        return []
    if again is not None:
        if kept and not kept[-1].endswith((b"\n", b"\r")):
            kept.append(b"\n")
        kept.append(again(out).replace("\n", os.linesep).encode("utf-8"))
    if not b"".join(kept).strip(b"\xef\xbb\xbf \r\n"):
        db_path.unlink()
        return out
    fd, tmp = _common._new_file_in(db_path.parent, f"{uuid.uuid4().hex}_", ".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(b"".join(kept))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, db_path)
    except BaseException:
        _common._unlink_own_temp(tmp)
        raise
    return out


# How long an edit of checksums.md5 is tried again while another program has the
# file open: a backup that reads the library, a virus scanner, an editor.
_CHECKSUMS_PATIENCE_S = 3.0


def _checksums_patiently(db_path: Path, act):
    """act(), tried again for a short while when Windows refuses `db_path` to
    it. A read-only file is not waited for, nor, a second time in one run, one
    that stayed refused. Raises OSError."""
    key = os.path.normcase(str(db_path))
    end, pause = time.monotonic() + _CHECKSUMS_PATIENCE_S, 0.02
    while True:
        try:
            done = act()
            _CHECKSUMS_STUCK.discard(key)
            return done
        except PermissionError:
            try:
                read_only = not os.stat(db_path).st_mode & S_IWRITE
            except OSError:
                read_only = False
            if read_only or key in _CHECKSUMS_STUCK or time.monotonic() >= end:
                _CHECKSUMS_STUCK.add(key)
                raise PermissionError(errno.EACCES, f"checksums.md5 is "
                                      f"{'read-only' if read_only else 'open in another program'}",
                                      str(db_path)) from None
        time.sleep(pause)
        pause = min(0.25, pause * 2)


def _checksums_changeable(db_path: Path) -> None:
    """Raises OSError when checksums.md5 is there and could not be written
    again now: read-only, or open in another program. Under the lock of the
    lines: the look itself holds the file, and another worker's line would be
    refused meanwhile."""
    if _path_state(db_path) == _PATH_ABSENT:
        return
    if not os.stat(db_path).st_mode & S_IWRITE:
        raise PermissionError(errno.EACCES, "it is read-only", str(db_path))
    with _md5_db_lock:
        _common._HeldFile(db_path, delete=True).close()


def _edit_checksum_lines(jxl_path: Path, add=(), drop=False) -> list:
    """Take the lines of this JXL out of its folder's checksums.md5 (`drop`),
    then add `add`. The lines taken out; OSError when it could not be done."""
    names = _names_of_lines(jxl_path) if drop else ()
    db = jxl_path.parent / CHECKSUMS_FILENAME

    def edit():
        taken = []
        if _append_checksum_line(db, "".join(f"{x}\n" for x in add), names, taken) is False:
            raise OSError(f"{db} stayed locked by another run")
        return taken
    return _checksums_patiently(db, edit)


def _checksum_lines_of(jxl_path: Path) -> list:
    """The lines of checksums.md5 that name this JXL, as they stand. "Could not
    read" is never "none": OSError."""
    names = _names_of_lines(jxl_path)
    db = jxl_path.parent / CHECKSUMS_FILENAME
    try:
        text = _checksums_patiently(db, lambda: db.read_text("utf-8-sig", "replace"))
    except FileNotFoundError:
        return []
    return [x.strip() for x in text.splitlines() if not x.lstrip().startswith("#")
            and len(x.split(None, 1)) == 2 and x.split(None, 1)[1].lstrip("*").strip() in names]


def _append_checksum_line(db_path: Path, entry: str, drop=(), taken=None):
    """Append one line to checksums.md5, serialized ACROSS PROCESSES (and first
    take out the lines of the names in `drop`, into `taken`). `entry` may be a function:
    the text that takes the place of the lines in `drop`, given them.

    _md5_db_lock (thread lock) only serializes this process; two manifest
    entries targeting the same folder are separate child processes, and their
    appends used to interleave mid-line, corrupting the db. The lock is a
    sibling `<db>.lock` file created O_EXCL with backoff. Fail-CLOSED on every
    path: a lock that cannot be taken means the line is NOT written (a missing
    entry reads as "no provenance recorded", which blocks deletions) — never a
    possibly-corrupt write. On Windows the holder keeps the lock file open
    with one byte of it locked and its marker in it (#769): a lock whose
    writer was killed is known at once (the byte is free, the marker is
    there) and taken over in place, and so is an EMPTY lock whose byte is free
    once it is older than _MD5_LOCK_EMPTY_S (a writer killed before its
    marker). Any other lock without the marker (its byte held, or no byte
    lock to test) is reclaimed when it is older than _MD5_LOCK_STALE_S, as
    before.
    """
    lock_path = db_path.parent / (db_path.name + ".lock")
    deadline = time.monotonic() + _MD5_LOCK_TIMEOUT_S
    last_err = None
    held = False            # this thread already holds the lock byte of `fd`
    while True:
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_RDWR
                         | getattr(os, "O_BINARY", 0))
            break
        except (FileExistsError, PermissionError) as e:
            # Windows answers a create on a lock file another writer is still
            # deleting ("delete pending") with ACCESS DENIED, not "exists": the
            # lock is simply held, so wait for it like any other (#547). Two
            # workers finishing in the same folder hit it; the line was then
            # dropped and the source kept although its JXL was fine.
            last_err = e
            try:
                age = time.time() - lock_path.stat().st_mtime
            except OSError:
                age = 0.0  # vanished between open and stat: retry immediately
            fd = _take_over_abandoned_lock(lock_path, age)
            if fd is not None:
                held = True
                break
            if age > _MD5_LOCK_STALE_S:
                # The route for a lock no handle holds (an older version's, or
                # a file system without byte locks): Windows refuses to delete
                # a lock a writer of this version keeps open.
                try:
                    lock_path.unlink()
                    continue
                except OSError:
                    pass  # someone else reclaimed it first, or its holder is alive
            if time.monotonic() >= deadline:
                if isinstance(last_err, PermissionError):
                    logger.warning(f"Could not lock {lock_path} ({last_err}) — provenance "
                                   f"line NOT recorded (fail closed)")
                else:
                    logger.warning(f"checksums.md5 stayed locked for "
                                   f"{_MD5_LOCK_TIMEOUT_S:.0f}s — provenance line for "
                                   f"{db_path.parent.name} NOT recorded (fail closed)")
                return False
            time.sleep(0.05)
        except OSError as e:
            logger.warning(f"Could not lock {lock_path} ({e}) — provenance line "
                           f"NOT recorded (fail closed)")
            return False
    # The lock is this thread's (created, or taken over). Windows: its lock
    # byte is held for as long as the file is open, and the marker says so —
    # a waiter that finds the marker and can take the byte knows the writer
    # is gone. Elsewhere, or where the byte cannot be locked: the file alone,
    # as before (reclaimed by its age).
    marker = None
    byte = held
    try:
        byte = held or _lock_byte_taken(fd, 2.0)
        if byte:
            marker = _MD5_LOCK_MAGIC + f"{os.getpid()}.{uuid.uuid4().hex[:12]}\n".encode("ascii")
            os.lseek(fd, 0, os.SEEK_SET)
            os.write(fd, marker)
            os.ftruncate(fd, len(marker))
    except OSError:
        marker = None
    if marker is None:
        # The file alone is the lock only where no byte can be locked. The
        # byte was ours and the marker failed, or the file is no longer
        # empty (another writer took it over and wrote its marker): not ours.
        # The file is read, not the error code: which errno a file system
        # without byte locks answers could not be measured.
        taken = byte
        if not taken:
            try:
                os.lseek(fd, 0, os.SEEK_SET)
                taken = os.read(fd, 1) != b""
            except OSError:
                taken = True
        os.close(fd)
        fd = None
        if taken:
            # Not ours to use (fail closed).
            logger.warning(f"Could not lock {lock_path} — provenance line NOT recorded "
                           f"(fail closed)")
            return False
    try:
        with _md5_db_lock:
            # S1: a writer killed inside its append leaves half a line — the
            # next line starts on a line of its own.
            if callable(entry):
                taken.extend(_lines_without(db_path, drop, entry))
                return True
            if drop:
                taken.extend(_lines_without(db_path, drop))
            if entry:
                torn = _ends_without_newline(db_path)
                with open(db_path, "a", encoding="utf-8") as f:
                    f.write(("\n" if torn else "") + entry)
        return True
    finally:
        if fd is not None:
            os.close(fd)
        _release_checksum_lock(lock_path, marker)

def store_md5_db(jxl_path: Path, md5: str):
    db_path = jxl_path.parent / CHECKSUMS_FILENAME
    entry = f"{md5}  {jxl_path.name}\n"
    return _append_checksum_line(db_path, entry)

def read_md5_db(jxl_path: Path) -> Optional[str]:
    db_path = jxl_path.parent / CHECKSUMS_FILENAME
    if not db_path.exists():
        return None
    target = jxl_path.name
    # The db is a plain text file that can be torn (crash mid-append), locked
    # by an AV scanner, or saved by Notepad with a BOM. Any read failure must
    # return None — "no provenance recorded" — because a caller either uses it
    # as a delete proof (None = fail-closed KEEP) or to REFUSE overwriting
    # (None = refuse). utf-8-sig swallows the BOM the plain utf-8 read turned
    # into a perpetual mismatch (2026-09-21 audit, item 23).
    try:
        with open(db_path, "r", encoding="utf-8-sig") as f:
            lines = f.readlines()
    except Exception:
        return None
    # Read from bottom to top to get the most recent entry
    for line in reversed(lines):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) == 2:
            stored_hash, stored_name = parts
            stored_name = stored_name.lstrip("*").strip()
            if stored_name == target:
                return stored_hash
    return None

def _line_is_the_jxls_own_md5(jxl_path: Path, stored) -> bool:
    """A-056 (2.31.1-dev11): True, with one WARNING, when the checksums.md5
    line for this JXL's name is the MD5 of the .jxl ITSELF — a file made by
    `md5sum *`, not by jxl-photo (its lines name every file by its own
    bytes). Asked only after the line failed its comparison; the caller then
    takes the file as one without a line (never as a proof to delete)."""
    if not stored:
        return False
    try:
        own = md5_of_file(jxl_path)
    except OSError:
        return False
    if own.lower() != str(stored).strip().lower():
        return False
    logger.warning(f" the checksums.md5 line for this name is the MD5 of the .jxl itself: "
                   f"a file made by md5sum, not by jxl-photo — read as no line | "
                   f"{jxl_path.name}")
    return True


# The JXL's OWN md5 is stored under the plain output name plus this suffix
# (e.g. "photo.jxl.jxl-md5"), alongside the "<source md5>  photo.jxl" line.
# read_md5_db matches names EXACTLY, so the suffixed key can never shadow or
# be returned by a plain-name lookup: databases written before this key
# existed (no self-hash line) and databases read by older versions (which
# never ask for the suffixed key) both keep working unchanged.
JXL_SELF_HASH_SUFFIX = ".jxl-md5"

# When the marks of an old archive are taken out, the JPEG that comes back then can
# be another than the one its line named (the same picture; its XMP written by
# another version of ExifTool). The new line names what comes back, or every check
# would fail; the sum of before stays under the JXL's name plus this suffix,
# filed right behind it. It holds while no newer line stands under the plain
# name. All zeros: no line said which JPEG it was. Older versions pass it over.
JPEG_BEFORE_SUFFIX = ".jpeg-before-md5"
_NOBODY_KNOWS = "0" * 32


def _names_of_lines(jxl_path) -> set:
    """The names under which checksums.md5 holds something of this JXL."""
    return {jxl_path.name + x for x in ("", JXL_SELF_HASH_SUFFIX, JPEG_BEFORE_SUFFIX)}


def _jpeg_before(jxl_path) -> "str | None":
    """The MD5 under JPEG_BEFORE_SUFFIX while it holds, else None."""
    try:
        text = (jxl_path.parent / CHECKSUMS_FILENAME).read_text("utf-8-sig")
    except (OSError, ValueError):
        return None
    for line in reversed(text.splitlines()):
        parts = line.strip().split(None, 1)
        name = parts[1].lstrip("*").strip() if len(parts) == 2 else ""
        if name == jxl_path.name:
            return None
        if name == jxl_path.name + JPEG_BEFORE_SUFFIX:
            return parts[0].lower()
    return None


def _jpeg_named(jxl_path) -> "str | None":
    """The MD5 of the JPEG this archive was made from, by its lines, or None."""
    before = _jpeg_before(jxl_path)
    if before is not None:
        return None if before == _NOBODY_KNOWS else before
    line = (read_md5_db(jxl_path) or "").lower()
    if not re.fullmatch(r"[0-9a-f]{32}", line) or _line_is_the_jxls_own_md5(jxl_path, line):
        return None
    return line


def store_jxl_self_hash_db(jxl_path: Path, md5: str):
    db_path = jxl_path.parent / CHECKSUMS_FILENAME
    entry = f"{md5}  {jxl_path.name}{JXL_SELF_HASH_SUFFIX}\n"
    return _append_checksum_line(db_path, entry)

def _file_checksum_lines(jxl_path: Path, src_md5: str, jxl_md5: Optional[str]) -> bool:
    """An output's lines (source md5, JXL self-hash) in its own folder's db.

    False, with a warning, when the db cannot be written (read-only, held open
    by a scanner): the run goes on, the output simply has no line, which every
    gate reads as "not proven" (fail closed), and the next deleting run
    settles it by reconstruction (#556)."""
    try:
        # A lock that timed out returns False (#579): reporting it as filed
        # skipped the retry at the end of the run. `is False`, not falsiness:
        # None is a write that raised nothing.
        if store_md5_db(jxl_path, src_md5) is False:
            return False
        if jxl_md5 and store_jxl_self_hash_db(jxl_path, jxl_md5) is False:
            return False
        return True
    except OSError as e:
        logger.warning(f"  checksum of {jxl_path.name} NOT recorded ({e}) — fail closed")
        return False


def read_jxl_self_hash_db(jxl_path: Path) -> Optional[str]:
    db_path = jxl_path.parent / CHECKSUMS_FILENAME
    if not db_path.exists():
        return None
    target = jxl_path.name + JXL_SELF_HASH_SUFFIX
    # Same hardening as read_md5_db: torn/locked/non-UTF8 db -> None, which
    # makes the caller fall back to the reconstruction proof (or refuse) —
    # never crash the run and never trust a half-read db (item 23).
    try:
        with open(db_path, "r", encoding="utf-8-sig") as f:
            lines = f.readlines()
    except Exception:
        return None
    # Read from bottom to top to get the most recent entry
    for line in reversed(lines):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) == 2:
            stored_hash, stored_name = parts
            stored_name = stored_name.lstrip("*").strip()
            if stored_name == target:
                return stored_hash
    return None

# --------------------------------------------─
# JXL DETECTION UTILITIES
# --------------------------------------------─

has_jbrd_box = _common.has_jbrd_box


_jbrd_box_state = _common._jbrd_box_state


# Round 115 (U-04): a master's integrity record (jxlphoto-codesum). Written
# into a JXL of a pixel encode only, never into a jbrd archive (JP-16).
CODESUM_PREFIX = _common.CODESUM_PREFIX
_codesum_token = _common._codesum_token
def _codesum_problem(*a, **k): return _common._codesum_problem(_G, *a, **k)
def _codesum_refusal(*a, **k): return _common._codesum_refusal(_G, *a, **k)
def _own_codesum_problem(*a, **k): return _common._own_codesum_problem(_G, *a, **k)
# Round 117 (U-29): the metadata verifier, in report mode (common).
def _metadata_diff(*a, **k): return _common._metadata_diff(_G, *a, **k)
def _metadata_check(*a, **k): return _common._metadata_check(_G, *a, **k)
def _metadata_judge(*a, **k): return _common._metadata_judge(_G, *a, **k)
def _metadata_keep_reason(*a, **k): return _common._metadata_keep_reason(_G, *a, **k)
def _log_metadata_summary(*a, **k): return _common._log_metadata_summary(_G, *a, **k)
def _metadata_summary_keys(*a, **k): return _common._metadata_summary_keys(_G, *a, **k)
# Round 126: the list of imperfect outputs (one copy each, common).
NP_PICTURE, NP_METADATA, NP_UNEXPECTED = (_common.NP_PICTURE, _common.NP_METADATA,
                                          _common.NP_UNEXPECTED)
NP_PIXELS, NP_DAMAGED, NP_UNSUPPORTED = (_common.NP_PIXELS, _common.NP_DAMAGED,
                                         _common.NP_UNSUPPORTED)
NP_ENVIRONMENT, NP_SAFETY, NP_POLICY = (_common.NP_ENVIRONMENT, _common.NP_SAFETY,
                                        _common.NP_POLICY)
LEFTOUT_PREFIX = _common.LEFTOUT_PREFIX
NOT_PERFECT_FILE = _common.NOT_PERFECT_FILE
_leftout_token = _common._leftout_token
def _note_not_perfect(*a, **k): return _common._note_not_perfect(_G, *a, **k)
def _note_handled(*a, **k): return _common._note_handled(_G, *a, **k)
def _note_kept(*a, **k): return _common._note_kept(_G, *a, **k)
def _note_kept_line(*a, **k): return _common._note_kept_line(_G, *a, **k)
def _set_failed_output_aside(*a, **k): return _common._set_failed_output_aside(_G, *a, **k)
def _reset_not_perfect(*a, **k): return _common._reset_not_perfect(_G, *a, **k)
def _finish_not_perfect(*a, **k): return _common._finish_not_perfect(_G, *a, **k)
def _configure_sending(*a, **k): return _common._configure_sending(_G, *a, **k)
def _note_failure_class(*a, **k): return _common._note_failure_class(_G, *a, **k)
_NPFailure, _NPValueFailure = _common._NPFailure, _common._NPValueFailure


def _note_refused(refused) -> None:
    """Round 127 fix pass 2 (B1 of its check): each refusal of the overwrite
    guard is H where it is decided, never read from words (an output named
    after the photo holds its name)."""
    for _s, _o, _w in refused or ():
        _note_not_perfect(_s, NP_SAFETY, f"refused: output {_o} already exists and {_w}",
                          output=_o, action="not converted (error)")


def _note_encode_failure(src_path, exc, output, lossless=True) -> None:
    """Round 127 fix pass 2 (B1 of its check): the list's class of an encode
    error from what the run knows, never from the words of its message: the
    class it was raised with (damaged, not transcodable losslessly, a
    metadata mismatch), else a file that is neither a JPEG nor a PNG by its
    content (a WebP named .jpg: not supported), else a JPEG or PNG the
    damage check finds damaged (a cut JPEG on the lossless route), else a
    JPEG no lossless archive can hold (its kind; on the `lossless` route the
    data after its picture, #1125). Anything else is left to the words: G or
    H only. Never raises."""
    try:
        if getattr(exc, "np_class", None) is not None or isinstance(exc, _MetadataMismatch):
            _note_failure_class(src_path, exc, output=output)
            return
        if Path(src_path).suffix.lower() in JXL_EXTS:
            return
        with open(src_path, "rb") as f:
            head = f.read(8)
        if head[:2] != b"\xff\xd8" and head[:8] != _PNG_SIGNATURE:
            _note_not_perfect(src_path, NP_UNSUPPORTED, f"{exc} (not a JPEG or PNG by its "
                              f"content)", output=output, action="not converted (error)")
            return
        _damage = _image_damage(src_path)
        if _damage and not _damage.startswith(_common.READ_ERROR_PREFIX):
            _note_not_perfect(src_path, NP_DAMAGED, f"{exc} (the image is damaged or cut "
                              f"short: {_damage})", output=output,
                              action="not converted (error)")
            return
        # Round 127 fix pass 3 (B2 of its check): a sound JPEG cjxl cannot
        # read (CMYK or YCCK, arithmetic coding) is not supported (F), read
        # from the JPEG's own header, never from the words of the error.
        if head[:2] == b"\xff\xd8" and str(exc).startswith("cjxl"):
            _kind = _jpeg_unsupported_kind(src_path)
            _tail = _jpeg_tail_too_long(src_path) if lossless and not _kind else None
            if _tail:
                # #1125: nor one with a long video after its picture.
                _kind = (f"{_tail:,} bytes after its picture, and a lossless archive "
                         f"holds at most {_JBRD_TAIL_MAX:,}")
            if _kind:
                _note_not_perfect(src_path, NP_UNSUPPORTED, f"{exc} ({_kind}: not supported)",
                                  output=output, action="not converted (error)")
    except Exception:
        pass


# #1125: the most bytes after a JPEG's picture a lossless archive can hold:
# the largest number the length field of the jbrd box's tail data takes
# (65793 + 2^22 - 1), a limit of the JXL format. Measured to the byte on cjxl
# 0.11.2, 0.12.0 and 0.13.0 (round 129). A Motion Photo's video is often
# longer: "cjxl" fails, exit 1, and the JPEG stays.
_JBRD_TAIL_MAX = 65793 + (1 << 22) - 1


def _jpeg_tail_too_long(path):
    """How many bytes follow this JPEG's picture when that is more than a
    lossless archive can hold (_JBRD_TAIL_MAX: a long Motion Photo), else
    None, also when it cannot be read."""
    try:
        end = _jpeg_main_eoi_end(Path(path))
        n = 0 if end is None else Path(path).stat().st_size - end
    except (OSError, RuntimeError, struct.error):
        return None
    return n if n > _JBRD_TAIL_MAX else None


def _whole_jpeg_hint(path, lossless="only the lossless transcode, --force-transcode, "
                                    "keeps the whole file") -> str:
    """What keeps the whole of a JPEG a lossy JXL does not hold: `lossless`,
    or that nothing but the JPEG does (#1125, _jpeg_tail_too_long). Asked only
    for a JPEG that is about to be named."""
    n = _jpeg_tail_too_long(path)
    if n:
        return (f"no JXL can: {n:,} bytes follow its picture and a lossless archive holds "
                f"at most {_JBRD_TAIL_MAX:,}; keep the JPEG")
    return lossless


def _jpeg_unsupported_kind(path):
    """What makes a sound JPEG one cjxl cannot read, from its own header: its
    frame is arithmetic-coded (SOF9-11, SOF13-15), has four components
    (CMYK/YCCK, also an Adobe APP14 with transform 2), or a sampling libjxl
    cannot rebuild (every factor 1 or 2: 4:1:1 cannot,
    _jpeg_sampling_unsupported); None otherwise or when it cannot be read --
    pure but for the read.

    Round 127 fix pass 4 (B2 of its check): the markers are walked segment
    by segment to the frame header, each skipped by its length, bounded only
    by the file (a CMYK JPEG holds its print profile, 1.8 or 2.7 MB of APP2,
    and a Photoshop XMP can pass 1 MiB, before its frame header: reading the
    first MiB only called them "the environment")."""
    try:
        with open(path, "rb") as f:
            total = os.fstat(f.fileno()).st_size
            if f.read(2) != b"\xff\xd8":
                return None
            adobe_ycck = False
            while f.tell() + 4 <= total:
                head = f.read(2)
                if len(head) < 2 or head[0] != 0xFF:
                    return None
                m = head[1]
                if m == 0xFF:
                    f.seek(-1, 1)               # a fill byte
                    continue
                if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:
                    continue                    # no length
                if m in (0xD9, 0xDA):
                    return None                 # EOI or a scan before any frame
                raw = f.read(2)
                if len(raw) < 2:
                    return None
                ln = int.from_bytes(raw, "big")
                if ln < 2 or f.tell() + ln - 2 > total:
                    return None
                if m == 0xEE:
                    seg = f.read(min(ln - 2, 16))
                    if seg[:5] == b"Adobe" and len(seg) >= 12 and seg[11] == 2:
                        adobe_ycck = True
                    f.seek(ln - 2 - len(seg), 1)
                    continue
                if m in (0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    return "an arithmetic-coded JPEG"
                if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                    seg = f.read(ln - 2)
                    if len(seg) < 6:
                        return None
                    n = seg[5]
                    if n == 4:
                        return "a CMYK or YCCK JPEG" if not adobe_ycck else "a YCCK JPEG"
                    return _jpeg_sampling_unsupported(seg, n)
                f.seek(ln - 2, 1)
    except OSError:
        return None
    return None


def _jpeg_sampling_unsupported(seg, n):
    """A frame header's (SOFn payload) sampling libjxl cannot rebuild, as
    words, or None. libjxl takes a JPEG only when every component's
    horizontal and vertical factor is 1 or 2 (libjxl's
    YCbCrChromaSubsampling::Set: 4:4:4, 4:2:2, 4:2:0, 4:4:0 written with
    factors 1 and 2) -- a grey JPEG too (round 127 fix pass 5, m5 of its
    check: 4x1/2x1/2x1, 3x1 everywhere and a grey 4x1, 3x3 or 4x4 were
    called supported); 4:1:1 (4x1 against 1x1) and the like it refuses
    (cjxl 0.13: "JxlEncoderProcessOutput failed")."""
    if n < 1 or len(seg) < 6 + 3 * n:
        return None
    hs = [seg[6 + 3 * i + 1] >> 4 for i in range(n)]
    vs = [seg[6 + 3 * i + 1] & 15 for i in range(n)]
    if not all(hs) or not all(vs):
        return None
    if any(f not in (1, 2) for f in hs + vs):
        return (f"a JPEG with {':'.join(f'{h}x{v}' for h, v in zip(hs, vs))} "
                f"{'chroma ' if n > 1 else ''}sampling")
    return None


def _drop_sent_originals(*a, **k): return _common._drop_sent_originals(_G, *a, **k)
def _drop_redundant_copies(*a, **k): return _common._drop_redundant_copies(_G, *a, **k)
_MetadataMismatch = _common._MetadataMismatch
def _log_codesum_none(*a, **k): return _common._log_codesum_none(_G, *a, **k)
def _dry_run_replaced(*a, **k): return _common._dry_run_replaced(_G, *a, **k)


_exif_box_rank = _common._exif_box_rank


reorder_jxl_boxes = _common.reorder_jxl_boxes

# --------------------------------------------─
# FILE FINDERS
# --------------------------------------------─

# Matched case-insensitively against f.suffix.lower(): globbing each spelling
# ("*.jpg", "*.JPG", ...) missed mixed case like "Photo.Jpg" on case-sensitive
# filesystems (Linux/macOS) — the file was skipped in silence.
JPEG_EXTS = frozenset({".jpg", ".jpeg", ".jfif", ".jpe"})
JXL_EXTS = frozenset({".jxl"})
PNG_EXTS = frozenset({".png"})


def _iter_by_ext(paths, exts, root=None, skip_tool_output=False, copies=None):
    """The files of `paths` with one of `exts`, sorted, each real file once
    (a folder reached twice through a junction is not converted twice), and
    how many sit in this tool's own output folders (skip_tool_output: True,
    or the set of folder names, _decode_output_folder_names). `copies`: the folder
    a search for JXLs to make JPEGs or PNGs of began in (_common._of_tiff_workflow).

    One lstat per candidate. The real path that dedups them is the folder's,
    resolved once per folder, plus the file's name; only a symbolic link to a
    file is resolved itself. Resolving every file opened each one twice
    (GetFinalPathNameByHandle) and was three quarters of a 40 000-file walk
    (#665): the wizard's file count and collision scan ask these finders."""
    # The keys are normcased strings, as Path equality compares them (case
    # folded on Windows), without a Path built and hashed per file.
    seen, files, skipped, kept = set(), [], 0, 0
    real_folders = {}
    sieve = _common._AsideSieve()
    _scan = _scan_state(root)
    for f in paths:
        _scan_tick(_scan, len(files), f)
        if f.suffix.lower() not in exts:
            continue
        # A JXL renamed after a failed round-trip check is never a source (#701).
        if f.suffix.lower() in JXL_EXTS and _is_error_output(f):
            continue
        try:
            st = os.lstat(f)
        except OSError:
            continue
        link = S_ISLNK(st.st_mode)
        if link:
            try:
                if not f.is_file():
                    continue
            except OSError:
                continue
        elif not S_ISREG(st.st_mode):
            continue
        if skip_tool_output and root is not None and _is_tool_output_path(
                f, root, None if skip_tool_output is True else skip_tool_output):
            skipped += 1
            continue
        try:
            name = str(f)
            parent = os.path.dirname(name)
            folder = real_folders.get(parent)
            if folder is None:
                folder = real_folders[parent] = str(f.parent.resolve())
            if sieve.passes_over(parent, folder):
                continue
            if copies is not None and _common._of_tiff_workflow(_G, f, copies):
                kept += 1
                continue
            if link:
                key = os.path.normcase(str(f.resolve()))
            else:
                key = os.path.normcase(os.path.join(folder, os.path.basename(name)))
        except OSError:
            continue
        if key not in seen:
            seen.add(key)
            files.append(f)
    _scan_done(_scan, len(files))
    sieve.say(_G)
    _common._say_tiff_workflow(_G, kept)
    return sorted(files), skipped


def find_jpegs_flat(input_path: Path):
    files, _ = _iter_by_ext(input_path.glob("*"), JPEG_EXTS)
    return files

# Folder names created ONLY by this tool's DECODE direction (recovered JPEGs
# and generic convert outputs). ENCODE-direction scans (JPEG/PNG -> JXL) skip
# them, otherwise auto mode re-encodes its own recovered files on every rerun
# (ping-pong). JXL finders are deliberately NOT filtered: encoder-produced
# folders (converted_jxl/, 16B_JXL/, ...) are legitimate decode sources.
# The shipped names; _decode_output_folder_names adds the run's own (rc7, A4).
_TOOL_DECODE_OUTPUT_FOLDERS = frozenset({
    "recovered_jpeg", "jpeg_recovered", "converted",
})


def _decode_output_folder_names(args=None) -> frozenset:
    """This tool's decode-direction output folder names, lowercased: the
    shipped ones always, plus — only in the modes that write there, from this
    run's arguments — the folder a mode 1/3 decode creates inside each source
    folder (RECOVERED_JPEG_FOLDER, or a non-default --output-name) and, in
    modes 6/7, the run's own --export-jpeg-folder. Only the shipped literals
    used to be read: with RECOVERED_JPEG_FOLDER = "JPEG_back" every auto run
    archived the last run's recovered JPEGs again, one folder deeper (rc7, A4;
    #710's rule). Never a name for every mode: with a symmetric setup
    (JPEG_SIBLING_FOLDER = "JPEG") the user's own JPEG folders were skipped in
    every run, nothing archived and exit 0 (the rc7 second review's R2). Mode
    4's folder is the token test of _is_tool_output_path.

    In modes 1/3 CONVERT_OUTPUT_FOLDER, when set, is the folder modes 1/3
    write (2.31.1-dev12, A-083: as the script or the settings overlay names
    it — only a non-default --output-name was read, so a renamed setting's
    folder was archived again; such a folder sits INSIDE each source folder,
    so it is never the user's own; "" = the direction's own folders, already
    named here). In modes 6/7 EXPORT_JPEG_FOLDER as the script or
    the overlay names it is NOT a name here: it may be the user's own JPEG
    folder (the symmetric setup again), so its files are judged one by one,
    by their content (_recovered_folder_by_setting, _drop_recovered_twins:
    A-058, R8c)."""
    names = set()
    mode = getattr(args, "mode", None) if args is not None else None
    if mode in (1, 3):
        if RECOVERED_JPEG_FOLDER:
            names.add(str(RECOVERED_JPEG_FOLDER).lower())
        for out_name in (getattr(args, "output_name", None), CONVERT_OUTPUT_FOLDER):
            if out_name and str(out_name).strip():
                names.add(str(out_name).strip().lower())
    if mode in (6, 7):
        # The run's own flag (the wizard's plan reads these finders without
        # main(), which copies it into EXPORT_JPEG_FOLDER: the review's N3).
        flag = getattr(args, "export_jpeg_folder", None)
        if flag and str(flag).strip():
            names.add(str(flag).strip().lower())
    return _TOOL_DECODE_OUTPUT_FOLDERS | names


def _recovered_folder_by_setting(args, names) -> Optional[str]:
    """EXPORT_JPEG_FOLDER (lowercased) when modes 6/7 take it from the script
    or the settings overlay and it is not one of `names` already (the shipped
    names, the run's --export-jpeg-folder), else None (A-058, the owner's
    P-04, 2.31.1-dev12). Such a folder is where this run's decode writes —
    and, in a symmetric setup, where the user's own JPEGs are (their recovery
    lands back on them): by its name nothing tells the two apart, so it is
    never skipped whole (the rc7 second review's R2: nothing archived, exit
    0). _drop_recovered_twins leaves out only the files in it that map to
    the JXL of another source of the run AND are proven copies of it by
    their content (_is_recovered_copy) — the recovered JPEGs that made every
    auto run from the third on end with exit 2. Not in mode 7 with an input subfolder:
    only that subfolder's files are sources there, so a recovered JPEG is
    never one unless the two names are the same — the symmetric setup."""
    mode = getattr(args, "mode", None) if args is not None else None
    if mode not in (6, 7):
        return None
    flag = getattr(args, "export_jpeg_folder", None)
    if flag and str(flag).strip():
        return None
    if mode == 7:
        sub = getattr(args, "export_subfolder", None)
        if (EXPORT_JPEG_SUBFOLDER if sub is None else sub):
            return None
    folder = str(EXPORT_JPEG_FOLDER or "").strip().lower()
    return folder if folder and folder not in names else None


def _recovered_twin_candidates(files, input_root, folder_lower) -> dict:
    """{file: [the files it shares its output with]} for each file in the
    first folder below the export marker named `folder_lower`
    (_recovered_folder_by_setting) whose output is also the output of a file
    of `files` outside that folder — modes 6/7 drop the first folder below
    the marker, so '<marker>/JPG/a.jpg' and '<marker>/<folder>/a.jpg' both
    make '<marker>/<JXL folder>/a.jxl'. The second MAY be what a decode of
    that JXL wrote; by its name alone it may also be another photo of the
    user's (the R8b second review's S1): only _is_recovered_copy tells. The
    key is resolve_output_*'s own: the anchor (_marker_anchor_index), the
    path below the first folder, the name without its suffix."""
    marker_lower = (EXPORT_MARKER or "").lower()
    if not marker_lower or not folder_lower:
        return {}
    own, taken = {}, {}
    for f in files:
        parts = Path(os.path.abspath(f)).parts
        idx = _marker_anchor_index(parts[:-1], input_root, marker_lower)
        if idx is None:
            continue
        below = parts[idx + 1:]
        tail = below[1:] if len(below) > 1 else below
        key = (os.path.normcase(os.path.join(*parts[:idx + 1])),
               os.path.normcase(os.path.join(*tail[:-1], Path(tail[-1]).stem)))
        if len(below) > 1 and below[0].lower() == folder_lower:
            own[f] = key
        else:
            taken.setdefault(key, []).append(f)
    return {f: taken[key] for f, key in own.items() if key in taken}


def _size_and_date(p):
    """(size, mtime_ns) of `p`, or None when it cannot be read (gone, no
    permission): part of a cached proof's key."""
    try:
        st = os.stat(p)
    except OSError:
        return None
    return (st.st_size, st.st_mtime_ns)


def _is_recovered_copy(twin: Path, others, input_root: Path, mode) -> bool:
    """True when `twin` (a file of the settings' EXPORT_JPEG_FOLDER whose
    output one of `others`, sources of the run in another folder, makes too:
    _recovered_twin_candidates) is PROVEN a copy of what that source is or
    was archived as (A-058, the owner's call on the R8b second review's S1,
    2.31.1-dev13):
      - the twin has the very bytes of that source (same size, same MD5):
        the JPEG that becomes that JXL. Asked FIRST (the R8c review): a
        recovered copy beside its unchanged original — the usual case — is
        settled by those two reads, with no checksums.md5 parsed per file
        (4 000 twins: 22 s of it) and no reconstruction for a db without
        self-hash lines (a djxl per twin: 163 s for 1 000 small JPEGs, in a
        dry run and in the wizard's count too);
      - or the lossless archive at that source's place
        (resolve_output_transcode: where a JPEG's archive lands in modes 6/7,
        on either route) is the twin's own — _archive_of: a jbrd box, its
        checksums.md5 line the twin's MD5, the JXL bound to that line by its
        content. A re-exported original (other bytes now) still has its
        recovery proven so.
    Anything else — no archive yet, no line, other bytes, a read that fails
    or raises — is no proof: the file stays a source, and the duplicate
    output check aborts the run as it did before 2.31.1-dev12 (exit 2, both
    files named). Only the files that share an output are read, never the
    rest of the folder — in a folder of recovered copies that is every copy
    and its original, once per run; each answer is kept for the run by the
    files' sizes and dates (_RECOVERED_TWIN_PROOFS)."""
    tid = _size_and_date(twin)
    if tid is None:
        return False
    for other in others:
        try:
            jxl = resolve_output_transcode(Path(other), mode, input_root, False)
        except (OSError, ValueError):
            jxl = None
        oid = _size_and_date(other)
        key = (os.path.normcase(str(twin)), tid, os.path.normcase(str(other)), oid,
               None if jxl is None else (os.path.normcase(str(jxl)), _size_and_date(jxl),
                                         _size_and_date(jxl.parent / CHECKSUMS_FILENAME)))
        proven = _RECOVERED_TWIN_PROOFS.get(key)
        if proven is None:
            # A proof that could not run is not one — and does not stop the
            # other one from being asked.
            try:
                proven = bool(oid is not None and oid[0] == tid[0]
                              and md5_of_file(twin) == md5_of_file(other))
            except Exception:
                proven = False
            if not proven:
                try:
                    proven = bool(jxl is not None and _archive_of(jxl, Path(twin)))
                except Exception:
                    proven = False
            _RECOVERED_TWIN_PROOFS[key] = proven
        if proven:
            return True
    return False


def _say_twin_progress(kind, folder, i, n):
    """Hand where A-058's proof is to the wizard's plan, when it asked
    (_TWIN_PROOF_PROGRESS); its failure never changes the proof's answer."""
    hook = _TWIN_PROOF_PROGRESS
    if hook is None:
        return
    try:
        hook(kind, folder, i, n)
    except Exception:
        pass


def _drop_recovered_twins(files, input_path: Path, args, names, kind: str):
    """`files` (the JPEG or the PNG sources a recursive finder found) without
    the PROVEN recovered copies in a folder only the settings name
    (_recovered_folder_by_setting, _recovered_twin_candidates,
    _is_recovered_copy), said in one INFO line. A file that shares its output
    with another source but is not proven a copy of it stays a source, said
    in one INFO line too: the duplicate output check then names both."""
    own = _recovered_folder_by_setting(args, names)
    if not own:
        return files
    candidates = _recovered_twin_candidates(files, input_path, own)
    if not candidates:
        return files
    mode = getattr(args, "mode", None)
    # Each candidate and its original are read whole: said while it lasts (a
    # folder of recovered copies is all candidates; the R8c review).
    proven, last = set(), time.monotonic()
    _say_twin_progress(kind, own, 0, len(candidates))
    for i, (f, others) in enumerate(candidates.items(), 1):
        if _is_recovered_copy(f, others, input_path, mode):
            proven.add(f)
        _say_twin_progress(kind, own, i, len(candidates))
        if time.monotonic() - last >= _TWIN_PROOF_TICK_S:
            last = time.monotonic()
            logger.info(f"  comparing the {kind} files of '{own}' (EXPORT_JPEG_FOLDER) with "
                        f"the files they share an output with: {i} of {len(candidates)}")
    if proven:
        logger.info(f"Skipped {len(proven)} {kind} file(s) in '{own}' (EXPORT_JPEG_FOLDER): "
                    f"recovered copies, proven by their content, of files the run takes "
                    f"from another folder")
    if len(proven) < len(candidates):
        logger.info(f"{len(candidates) - len(proven)} {kind} file(s) in '{own}' "
                    f"(EXPORT_JPEG_FOLDER) make the same output as a file of another "
                    f"folder but are not proven copies of it (no archive line with their "
                    f"MD5, other bytes): kept as sources")
    return [f for f in files if f not in proven]


def _is_tool_output_path(p: Path, root: Path, names=None) -> bool:
    """True if any folder component BETWEEN the scan root and the file is a
    known decode-output folder (`names`, default _decode_output_folder_names()),
    or carries mode 4's decode suffix (_<JPEG_SUFFIX_REPLACE_DEC>). Evaluated
    RELATIVE to the scan root, so pointing the tool directly AT a folder named
    'converted'/'recovered_jpeg' (e.g. to re-archive recovered JPEGs) still
    works — only files NESTED inside such folders below the root are skipped.

    A path of the walk itself starts with the root's own parts: those are
    cut off directly — relative_to compares every parent and was half of a
    20 000-JPEG count (#665); any other path still goes through it.
    """
    if names is None:
        names = _decode_output_folder_names()
    # Mode 4's decode folder holds JPEG_SUFFIX_REPLACE_DEC as a TOKEN, where
    # _replace_suffix_token put it: bounded by _, -, a space or the ends, at
    # any position ("shoot JPEG_recovered", "JPEG_recovered_shoot") — not only
    # at the end after "_" (the review's S3: those layouts nested on every run).
    # Not when the decode writes the very token the encode reads
    # (JPEG_SUFFIX_REPLACE_DEC = JPEG_SUFFIX_TO_REPLACE: shoot_JPEG <->
    # shoot_JXL, a round trip that never nests): those are the user's own
    # JPEG folders (the second review's R2).
    _dec = (JPEG_SUFFIX_REPLACE_DEC or "").lower()
    token = (re.compile(r"(?:^|[_\- ])" + re.escape(_dec) + r"(?=$|[_\- ])")
             if _dec and _dec != (JPEG_SUFFIX_TO_REPLACE or "").lower() else None)
    root_parts = root.parts
    parts = p.parts
    if parts[:len(root_parts)] == root_parts:
        rel_parts = parts[len(root_parts):]
    else:
        try:
            rel_parts = p.relative_to(root).parts
        except ValueError:
            rel_parts = parts
    for part in rel_parts[:-1]:
        low = part.lower()
        if low in names or (token and token.search(low)):
            return True
    return False


def find_jpegs_recursive(input_path: Path, args=None):
    names = _decode_output_folder_names(args)
    files, skipped = _iter_by_ext(_common._walk_of(_G, input_path), JPEG_EXTS,
                                  root=input_path, skip_tool_output=names)
    if skipped:
        logger.info(f"Skipped {skipped} JPEG file(s) inside toolkit output folders "
                    f"({', '.join(sorted(names))})")
    return _drop_recovered_twins(files, input_path, args, names, "JPEG")

def find_jxls_flat(input_path: Path, copies=False):
    files, _ = _iter_by_ext(input_path.glob("*"), JXL_EXTS, copies=input_path if copies else None)
    return files

def find_jxls_recursive(input_path: Path, copies=False):
    # Unfiltered on purpose: encoder/transcoder-produced JXL folders are
    # legitimate decode sources (the round-trip depends on finding them).
    files, _ = _iter_by_ext(_common._walk_of(_G, input_path), JXL_EXTS, copies=input_path if copies else None)
    return files

def find_pngs_recursive(input_path: Path, args=None):
    names = _decode_output_folder_names(args)
    files, skipped = _iter_by_ext(_common._walk_of(_G, input_path), PNG_EXTS, root=input_path,
                                  skip_tool_output=names)
    if skipped:
        logger.info(f"Skipped {skipped} PNG file(s) inside toolkit output folders")
    return _drop_recovered_twins(files, input_path, args, names, "PNG")

def _without_links(args, groups, exts, copies=False):
    """The photos a search of this run gave, in their groups, without those that modes 6 and 7 leave
    out because of a link (_common._links_settle). `exts`: the kinds this run takes; `copies`: its
    JXLs are wanted to make JPEGs or PNGs of."""
    names = _decode_output_folder_names(args)

    def place(f):               # both routes put a file of one kind into the same folder there
        return _planned_output(f, args, lossless=False)

    def takes(f):
        ext = f.suffix.lower()
        if ext not in exts or place(f) is None:
            return False
        if ext in JXL_EXTS:
            return not (_is_error_output(f)
                        or copies and _common._of_tiff_workflow(_G, f, args.input))
        return not _is_tool_output_path(f, args.input, names)
    return _common._links_settle(_G, [(files, place) for files in groups], takes)


def find_pngs_flat(input_path: Path):
    files, _ = _iter_by_ext(input_path.glob("*"), PNG_EXTS)
    return files

# --------------------------------------------─
# SMART RECONVERT CHECK
# --------------------------------------------─

def should_process(src: Path, dst: Path, smart: bool, reconvert_val: bool) -> bool:
    """Check if file should be processed based on reconvert settings.
    smart=True: only process if src is newer than dst (or dst doesn't exist)
    smart=False: process based on reconvert_val (True=reconvert, False=skip)

    Round 122 (U-31): an output that cannot be looked at is processed, and
    the worker reports it as the file's error (_existing_output_or_error):
    never a skip, never written over unjudged.
    """
    if _path_state(dst) != _PATH_PRESENT:
        return True
    if smart:
        # Check if source is newer than destination. A file vanishing between
        # the exists() above and these stats (TOCTOU) must not raise: this runs
        # BEFORE the worker's own try block, so the exception escaped as a bare
        # "error" with no useful message. Treat it as stale and attempt the
        # conversion, exactly like the TIFF encoder/decoder do.
        try:
            return src.stat().st_mtime > dst.stat().st_mtime
        except OSError:
            return True
    # Not smart mode: use reconvert_val
    return reconvert_val

# --------------------------------------------─
# SAFETY CONFIRMATIONS
# --------------------------------------------─

def confirm_deletion_jpeg() -> bool:
    """Confirmation for lossless transcode deletion (simple yes)."""
    print()
    print(" [!] WARNING -- DELETE_SOURCE is enabled")
    print(" Source files will be deleted after successful operation.")
    print(" This is IRREVERSIBLE. Type 'yes' to confirm.")
    print()
    try:
        answer = input(" > ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        answer = ""
    if answer == "yes":
        print(" Confirmed.")
        print()
        return True
    else:
        print(" Cancelled.")
        print()
        return False

def confirm_deletion_lossy() -> bool:
    """Confirmation for lossy convert deletion (requires HHMM for safety)."""
    print()
    print(" [!] WARNING -- DELETE_SOURCE is enabled for LOSSY conversion")
    print(" Source files will be PERMANENTLY DELETED after conversion.")
    print(" This operation involves LOSSY compression and is IRREVERSIBLE.")
    print()
    now_str = datetime.now().strftime("%H%M")
    print(f" Type the current time ({now_str}) to confirm you understand the risks.")
    print(" (Any other input will cancel)")
    print()
    try:
        answer = input(" > ").strip()
    except (EOFError, KeyboardInterrupt):
        answer = ""
    if answer == now_str:
        print(" Confirmed.")
        print()
        return True
    else:
        print(" Cancelled.")
        print()
        return False

# --------------------------------------------─
# COMMAND ROUTING (Auto-detect)
# --------------------------------------------─

def determine_command(input_path: Path, force_transcode: bool = False,
                      force_convert: bool = False) -> tuple:
    """Determine which command to run based on input file.
    Returns (command_str, auto_decode_bool, explanation)
    """
    if force_transcode:
        # Forced transcode on a JXL means forced lossless DECODE (jbrd-gated
        # per file); on anything else it's a lossless encode.
        auto_decode = input_path.suffix.lower() == '.jxl'
        return ("transcode", auto_decode, "Forced transcode")
    if force_convert:
        return ("convert", False, "Forced convert")

    if not input_path.exists():
        return ("error", False, f"Input not found: {input_path}")

    # Single file detection
    if input_path.is_file():
        ext = input_path.suffix.lower()

        if ext in ('.jpg', '.jpeg', '.jfif', '.jpe'):
            # JPEG -> always transcode encode (lossless)
            return ("transcode", False, "JPEG detected: lossless encode to JXL")

        elif ext == '.jxl':
            # JXL -> check for jbrd box. A box that cannot be read is
            # "cannot tell" (A-013's family): an error for the file, never
            # the lossy decode of what may be a JPEG archive.
            _jb = _jbrd_box_state(input_path)
            if _jb is None:
                return ("error", False, f"Cannot tell whether {input_path.name} is a "
                        f"lossless JPEG archive: the file could not be read (locked by "
                        f"another program, or gone?) — run again")
            if _jb:
                return ("transcode", True, "JXL with jbrd detected: lossless decode to JPEG")
            else:
                return ("convert", False, "JXL without jbrd: convert (lossy decode)")

        elif ext == '.png':
            # PNG -> convert to JXL (no lossless transcode for PNG)
            return ("convert", False, "PNG detected: encode to JXL")

        else:
            return ("error", False, f"Unsupported extension: {ext}")

    else:
        # Directory - will be handled by respective commands
        # Default to transcode for mixed content? Or require explicit?
        return ("auto", False, "Directory detected: will check contents")

# --------------------------------------------─
# TRANSCODE IMPLEMENTATION
# --------------------------------------------─

def resolve_output_transcode(src_path: Path, mode: int, input_root: Path, decode: bool,
                             single_file: bool = False) -> Path:
    out_ext = ".jpg" if decode else ".jxl"
    conv_folder = RECOVERED_JPEG_FOLDER if decode else CONVERTED_JXL_FOLDER
    input_root = Path(input_root)
    sibling_jxl = JPEG_SIBLING_FOLDER if decode else JXL_SIBLING_FOLDER
    exp_out = EXPORT_JPEG_FOLDER if decode else EXPORT_JXL_FOLDER
    sfx_from = JXL_SUFFIX_TO_REPLACE if decode else JPEG_SUFFIX_TO_REPLACE
    sfx_to = JPEG_SUFFIX_REPLACE_DEC if decode else JXL_SUFFIX_REPLACE

    def _warn_if_outside(result: Path) -> Path:
        # Modes 4/5 can land OUTSIDE the input tree for files at its root —
        # surface that (same warning as the TIFF encoder/decoder).
        # Modes 4/5 accept a single FILE as input: testing the output against
        # the file itself can never pass (a path is never "under" a file), and
        # testing against the file's parent still flags EVERY legitimate
        # single-file mode-4/5 run: those modes write a SIBLING of the file's
        # folder by design. The tree such a run must stay inside is the folder
        # holding that sibling pair. The single_file flag is explicit because
        # the callers disagree on what input_root means: cmd_transcode and
        # cmd_convert pass the file's PARENT here, cmd_auto passes the FILE —
        # an is_file() inference alone fired for one and never for the other
        # (2026-09-21 audit, item 29; recompressor pattern).
        if single_file:
            anchor = input_root.parent.parent if input_root.is_file() else input_root.parent
        else:
            anchor = input_root
        if result is not None and not _is_relative_to(result, anchor):
            logger.warning(f"Output outside input tree: {src_path.name} -> {result}")
        return result

    if mode == 0:
        if input_root != src_path.parent:
            return input_root / src_path.with_suffix(out_ext).name
        return src_path.parent / src_path.with_suffix(out_ext).name
    elif mode == 1:
        return src_path.parent / conv_folder / src_path.with_suffix(out_ext).name
    elif mode == 2:
        return input_root / src_path.with_suffix(out_ext).name
    elif mode == 3:
        return src_path.parent / conv_folder / src_path.with_suffix(out_ext).name
    elif mode == 4:
        # Folder suffix replacement (aligned with encoder/decoder mode 4)
        old_name = src_path.parent.name
        new_name = _replace_suffix_token(old_name, sfx_from, sfx_to)
        if new_name == old_name:
            new_name = old_name + "_" + sfx_to
            logger.warning(f"'{sfx_from}' not found as a token in '{old_name}', using '{new_name}'")
        return _warn_if_outside(src_path.parent.parent / new_name / src_path.with_suffix(out_ext).name)
    elif mode == 5:
        # Sibling folder (aligned with encoder/decoder mode 5)
        return _warn_if_outside(src_path.parent.parent / sibling_jxl / src_path.with_suffix(out_ext).name)
    elif mode in (6, 7):
        # Match only path *directory* parts (parts[:-1]); a file whose own
        # name happens to start/end with the marker is not an anchor.
        src_path = Path(os.path.abspath(src_path))          # A-060
        parts = src_path.parts
        marker_lower = EXPORT_MARKER.lower()
        # Match folders starting or ending with EXPORT_MARKER case-insensitively
        export_idx = _marker_anchor_index(parts[:-1], input_root, marker_lower)
        if export_idx is None:
            # Files outside the export marker must be ignored in modes 6/7.
            return None
        export_dir = Path(*parts[:export_idx + 1])
        if mode == 6:
            # Mode 6: any file inside export marker folder
            rel_parts = src_path.relative_to(export_dir).parts
            if not rel_parts:
                return None  # The marker matched the filename itself
            rel = Path(*rel_parts[1:]) if len(rel_parts) > 1 else Path(rel_parts[0])
        else:
            if EXPORT_JPEG_SUBFOLDER:
                # Case-insensitive match on the subfolder component
                # (Path.relative_to is case-sensitive on Linux).
                rel_parts = src_path.relative_to(export_dir).parts
                if not rel_parts or rel_parts[0].lower() != EXPORT_JPEG_SUBFOLDER.lower():
                    return None
                rel = Path(*rel_parts[1:]) if len(rel_parts) > 1 else Path(src_path.name)
            else:
                rel_parts = src_path.relative_to(export_dir).parts
                if not rel_parts:
                    return None  # The marker matched the filename itself
                rel = Path(*rel_parts[1:]) if len(rel_parts) > 1 else Path(rel_parts[0])
        return export_dir / exp_out / rel.with_suffix(out_ext)
    elif mode == 8:
        return src_path.parent / src_path.with_suffix(out_ext).name
    else:
        raise ValueError(f"Invalid mode: {mode}")

def _existing_output_or_error(src_path: Path, final_path: Path):
    """Round 122 (U-31): (overwritten, None) for an output that is there or
    absent, (None, error result) for one whose state cannot be read: the
    file's error, nothing written (it used to be read as "absent" and
    written over without the guards' judgement)."""
    _state = _path_state(final_path)
    if _state != _PATH_UNREADABLE:
        return _state == _PATH_PRESENT, None
    n, total = next_count()
    why = (f"the existing output {Path(final_path).name} cannot be looked at (access "
           f"denied?): nothing was written and the source is kept")
    logger.error(f"[{n}/{total}] ERROR | {Path(src_path).name} | {why}")
    return None, (str(src_path), "error", why, None)


def encode_one_transcode(src_path: Path, write_path: Path, final_path: Path, 
                         reconvert_val: bool, effort: int, smart: bool) -> tuple:
    _note_handled([(src_path, final_path)])         # round 126: the list's folder
    # The pool submits every task up front, so a run that has given up cannot
    # stop scheduling — it stops HERE instead. Queued files return untouched
    # and are reported as "not attempted", never as errors.
    _why = _aborted()
    if _why:
        return (str(src_path), "aborted", _why, None)

    # Check if should process - pass both smart and reconvert_val
    if not should_process(src_path, final_path, smart, reconvert_val):
        n, total = next_count()
        if smart:
            logger.info(f"[{n}/{total}] SKIP (up to date) | {src_path.name}")
        else:
            logger.info(f"[{n}/{total}] SKIP (exists) | {src_path.name}")
        _note_existing_leftout(src_path, final_path)        # round 126
        return (str(src_path), "skipped", str(final_path), None)
    
    overwritten, _unreadable = _existing_output_or_error(src_path, final_path)
    if _unreadable:
        return _unreadable

    # Initialized BEFORE any statement that can raise (md5 read, mkdir, the
    # codec itself) so the except handler always has them (same pattern as
    # the decode functions).
    output_dirty = False
    jxl_md5 = None
    # Never write under the final name without staging: a run killed
    # externally (idle-timeout kill, Ctrl+C, power loss) would leave a
    # TRUNCATED file at the final path with a NEW mtime, which the next
    # skip-existing/smart-sync run then treats as done forever. Write to a
    # uuid temp BESIDE the final and swap it in with an atomic same-folder
    # os.replace only after the integrity check passed.
    #
    # The temp ends in ".tmp", NOT the final extension (the v2.1.1
    # repair-jbrd rule: ".tmp, not .jxl"): a run killed between the write
    # and the os.replace below would otherwise leave an adoptable
    # "<uuid>_<name>.jxl" beside the final — this folder is scanned again
    # on the next run, and the orphan would be picked up as real input
    # (2026-09-21 audit, item 26). os.replace does not care about the
    # extension, and cjxl picks the JXL writer for an unknown extension
    # (verified against cjxl 0.12.0).
    _promote_local = write_path == final_path
    if _promote_local:
        write_path = final_path.parent / f"{uuid.uuid4().hex}_{final_path.name}.tmp"
    _pre_identity = _capture_output_identity(write_path, final_path)

    try:
        write_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass

    try:
        _at_read = _stat_identity(src_path)     # #1114: before the first read
        src_md5 = md5_of_file(src_path) if STORE_MD5 else None

        # Determine if this is an encode (JPEG -> JXL) or decode (JXL -> JPEG)
        is_jpeg_encode = src_path.suffix.lower() in ('.jpg', '.jpeg', '.jfif', '.jpe')

        # From this point the tool writes to write_path; on failure the
        # partial output must be removed (see except below).
        if not is_jpeg_encode:
            # Unreachable by construction (encode_pairs only ever receives
            # JPEG-family extensions — the split in _process_file_group is by
            # extension). If it is ever reached, a plain djxl would re-encode
            # the JXL lossy with NO jbrd/MD5/integrity protection — refuse.
            raise RuntimeError(f"encode_one_transcode received a non-JPEG input: {src_path.name}")

        output_dirty = True
        # Plain Exif/xml boxes unless COMPRESS_METADATA_BOXES: IrfanView reads
        # no EXIF from a Brotli-compressed (brob) box, the cjxl default (#562);
        # the reconstructed JPEG is the same either way.
        r = _run_captured(
            ["cjxl", str(src_path), str(write_path), "--lossless_jpeg=1",
             "--effort", str(effort)] + _metadata_boxes_flag() + _jpeg_archive_flags(),
            CODEC_TIMEOUT
        )
        if r.returncode != 0:
            raise RuntimeError(f"cjxl: {_stderr_tail(r.stderr)}")

        # The lossless transcode ALWAYS carries the jbrd box: cjxl fails on a
        # JPEG it cannot rebuild bit for bit (CMYK, arithmetic coding, 4:1:1
        # sampling — cjxl 0.12.0). A JXL without one means cjxl read the file
        # as ANOTHER format (a PNG named .jpg) and encoded its pixels at its
        # own default distance: lossy, logged as OK, in the path that promises
        # a reversible archive. An error for the file (#654), the mirror of
        # the decode side's jbrd rule: the except below removes the output,
        # the source stays. This branch used to write provenance markers and
        # a History entry into such a JXL and swallowed their failure at
        # DEBUG; the path writes no XMP any more. A jbrd container never got
        # any: appended XMP breaks djxl --reconstruct_jpeg when the JPEG had
        # XMP (the v2.0.0+ data-loss bug) — its provenance is checksums.md5
        # (see _provenance_filter and the delete gate's reconstruction test).
        _jb = _jbrd_box_state(write_path)
        if _jb is None:
            raise RuntimeError(
                "the JXL just written could not be read back to check its jbrd box "
                "(locked by another program, or gone?) — cannot tell whether it is a "
                "lossless archive")
        if not _jb:
            raise _NPFailure(
                NP_UNSUPPORTED,
                "cjxl did not transcode it losslessly: the JXL has no jbrd box, so "
                "the file could not be rebuilt from it (not a JPEG cjxl can "
                "transcode — another format named .jpg?). --force-convert "
                "encodes its pixels instead")

        reorder_jxl_boxes(write_path)

        # Validate EVERY successful output (a tool returning 0 does not
        # guarantee a well-formed file); only then record the checksum —
        # the MD5 db must never claim coverage of an invalid output.
        if not _verify_file_integrity(write_path):
            raise RuntimeError("tool returned 0 but the output failed the integrity check")

        # An older archive leaves its place only for one that is proven: this
        # JXL gives this very JPEG back.
        if (os.path.normcase(str(final_path)) in _NEW_EXPORTS
                and not _jxl_reconstructs_to(write_path, src_path)):
            raise RuntimeError("the new JXL does not give this JPEG back byte for byte, so the "
                               "one that is there stays")

        # #1114: before the checksum lines -- with staging they are filed here.
        _refuse_if_changed_while_encoded(src_path, _at_read)
        if src_md5:
            # Also record the JXL's OWN md5 under the suffixed key. The plain
            # entry binds the db to the SOURCE's bytes; this one binds it to
            # the OUTPUT's — the decode-side gates can then prove the JXL on
            # disk is the very file this run wrote, not a swapped same-named
            # replacement. Hashed AFTER reorder_jxl_boxes + the integrity
            # check, so it is the exact bytes that reached the destination.
            jxl_md5 = md5_of_file(write_path)
            if not _promote_local:
                # Staging: the staging db, under the final name (no uuid).
                # The mover files the lines at the destination.
                checksum_path = write_path.parent / final_path.name
                store_md5_db(checksum_path, src_md5)
                store_jxl_self_hash_db(checksum_path, jxl_md5)

        if _promote_local:
            # Atomic same-folder swap: the final name only ever names a
            # verified, complete file. A failure raises into the except
            # handler, which deletes the temp.
            _refuse_if_source_changed(src_path, final_path)     # A-017
            _refuse_if_changed_while_encoded(src_path, _at_read)
            _why = (_output_changed_since_planned(final_path)
                    or _set_old_archive_aside(final_path))
            if _why:
                raise RuntimeError(f"REFUSED to write {final_path.name}: {_why}")
            try:
                _swap_into_place(write_path, final_path)
            except BaseException:
                _old_archive_back(final_path)
                raise
            _new_export_landed(final_path)
            # The lines only AFTER the swap (#556). Filed first, they named a
            # file the swap had not replaced yet: a run stopped in between
            # left the OLD archive under the NEW source's checksum. Stopped
            # here instead, the JXL has no line yet, and the next deleting
            # run adopts it by reconstruction.
            if src_md5:
                _file_checksum_lines(final_path, src_md5, jxl_md5)
        _warn_if_source_gone(src_path, _at_read)

        n, total = next_count()
        label = "RECONVERT" if overwritten else "OK"
        logger.info(f"[{n}/{total}] {label} | {src_path.name} -> {final_path.name}")
        # result[4] carries the JXL self-hash so the staging mover can file it
        # next to the source hash at the destination.
        return (str(src_path), "reconvert" if overwritten else "ok", str(final_path),
                src_md5, jxl_md5)
    except Exception as e:
        # Remove any partial output produced by THIS run (identity-checked) so
        # the next run does not mistake it for a completed conversion — but
        # never a good pre-existing file the codec never touched.
        if output_dirty:
            _delete_partial_if_written(write_path, final_path, _pre_identity)
        n, total = next_count()
        logger.error(f"[{n}/{total}] ERROR | {src_path.name} | {e}")
        # Was the disk the real cause? The codec exits 0 while writing a
        # truncated file when the volume is full, so this arrives as an
        # integrity failure with nothing pointing at the drive.
        try:
            _need = src_path.stat().st_size
        except OSError:
            _need = 0
        _abort_if_disk_full(write_path.parent, _need)
        _note_encode_failure(src_path, e, final_path)   # round 127 fix pass 2 (B1)
        return (str(src_path), "error", str(e), None)

def _same_file_there(made, final_path: Path) -> bool:
    """Is the file at `final_path` byte for byte `made` (bytes, or a file)? Never
    True on a doubt: it is then replaced, or refused, as ever."""
    try:
        if _path_state(final_path) != _PATH_PRESENT:
            return False
        size = len(made) if isinstance(made, bytes) else os.path.getsize(made)
        if not size or os.path.getsize(final_path) != size:
            return False
        with (io.BytesIO(made) if isinstance(made, bytes) else open(made, "rb")) as a, \
                open(final_path, "rb") as b:
            while True:
                x, y = a.read(1 << 20), b.read(1 << 20)
                if x != y:
                    return False
                if not x:
                    return True
    except OSError:
        return False


_line_cache: dict = {}          # checksums.md5 -> ((size, mtime_ns), {name: its last hash})
_line_cache_lock = threading.Lock()


def _last_lines(folder: Path) -> dict:
    """{name: hash} of a folder's checksums.md5, the last line about a name as in
    read_md5_db, read once for all its files; {} for none, or one that cannot be read."""
    db = Path(folder) / CHECKSUMS_FILENAME
    try:
        st = db.stat()
        with _line_cache_lock:
            at, lines = _line_cache.get(str(db), (None, None))
            if at == (st.st_size, st.st_mtime_ns):
                return lines
            lines = {}
            with open(db, "r", encoding="utf-8-sig") as f:
                for line in f:
                    parts = line.strip().split(None, 1)
                    if len(parts) == 2 and not line.strip().startswith("#"):
                        lines[parts[1].lstrip("*").strip()] = parts[0]
            _line_cache[str(db)] = (st.st_size, st.st_mtime_ns), lines
            return lines
    except (OSError, ValueError):
        return {}


def _lines_prove_same(jxl_path: Path, jpeg_path: Path) -> bool:
    """Do the two lines the encoder filed for this JXL say, without djxl, that the
    JPEG at `jpeg_path` is the one it was made from? The JPEG has the MD5 of the
    line under the JXL's name, and the JXL that of its own line: a name alone
    could be another file's by now, or a damaged one's. Else it is decoded."""
    lines = _last_lines(jxl_path.parent)
    jpeg, own = lines.get(jxl_path.name), lines.get(jxl_path.name + JXL_SELF_HASH_SUFFIX)
    if not jpeg or not own or jpeg == own:
        return False
    try:
        return (_path_state(jpeg_path) == _PATH_PRESENT and md5_of_file(jpeg_path) == jpeg
                and md5_of_file(jxl_path) == own)
    except OSError:
        return False


def _dry_same_jpegs(dry_pairs, workers, verify=True) -> set:
    """The outputs of a dry run's plan [(jxl, jpeg, would it run)] that a real run
    would leave alone: the JPEG that is there is the one this JXL gives back
    (decode_one_transcode, "same"). Asked of the checksum lines, then of djxl, in
    memory, and only for a JXL that would run over a JPEG that is there."""
    def same(pair):
        jxl, out, go = pair
        if not go or jxl.suffix.lower() != ".jxl" or _path_state(out) != _PATH_PRESENT \
                or _jbrd_box_state(jxl) is not True:
            return None
        if verify and _lines_prove_same(jxl, out):
            return out
        data = _jxl_rebuilt_jpeg(jxl)
        if not data or not _same_file_there(data, out):
            return None
        stored = read_md5_db(jxl)               # a line it does not match: the real run's error
        if stored is not None and hashlib.md5(data).hexdigest() != stored \
                and not _line_is_the_jxls_own_md5(jxl, stored):
            return None
        return out
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futures = [pool.submit(same, pair) for pair in dry_pairs]
        found = set()
        try:
            for fut in _as_completed(futures):
                found.add(fut.result())
        except BaseException:               # a Ctrl+C: the queued ones do not start
            pool.shutdown(wait=False, cancel_futures=True)
            raise
        return found - {None}


def decode_one_transcode(jxl_path: Path, write_path: Path, final_path: Path,
                         verify: bool, reconvert_val: bool, smart: bool) -> tuple:
    _note_handled([(jxl_path, final_path)])         # round 126: the list's folder
    # The pool submits every task up front, so a run that has given up cannot
    # stop scheduling — it stops HERE instead. Queued files return untouched
    # and are reported as "not attempted", never as errors.
    _why = _aborted()
    if _why:
        return (str(jxl_path), "aborted", _why, None)

    # Lossless JXL -> JPEG recovery (djxl, jbrd-gated below). Only .jxl inputs
    # ever reach this function — _process_file_group splits encode (JPEG ->
    # encode_one_transcode) from decode before submitting.
    is_jxl_decode = jxl_path.suffix.lower() == '.jxl'

    # Check if should process - pass both smart and reconvert_val
    if not should_process(jxl_path, final_path, smart, reconvert_val):
        n, total = next_count()
        if smart:
            logger.info(f"[{n}/{total}] SKIP (up to date) | {jxl_path.name}")
        else:
            logger.info(f"[{n}/{total}] SKIP (exists) | {jxl_path.name}")
        return (str(jxl_path), "skipped", str(final_path), None)

    # Force-transcode decode is documented as requiring a jbrd box for lossless
    # recovery. Without jbrd, djxl would re-encode lossy and silently label it as
    # lossless, risking data loss (especially with --delete-source). Reject these
    # files early and log them for review.
    overwritten, _unreadable = _existing_output_or_error(jxl_path, final_path)
    if _unreadable:
        return _unreadable

    # Initialized before ANY early raise (jbrd check, mkdir) so the except
    # handler never hits unbound variables.
    output_dirty = False
    # Never write under the final name without staging (see
    # encode_one_transcode): uuid temp beside the final + atomic os.replace
    # after the integrity check. The ".tmp" suffix (not the final ".jpg")
    # follows the same rule as there: no orphan adoptable as real input
    # (item 26); djxl needs --output_format for a non-standard extension,
    # added on the command below.
    _promote_local = write_path == final_path
    if _promote_local:
        write_path = final_path.parent / f"{uuid.uuid4().hex}_{final_path.name}.tmp"
    _pre_identity = _capture_output_identity(write_path, final_path)

    try:
        _jb = _jbrd_box_state(jxl_path) if is_jxl_decode else True
        if _jb is None:
            raise RuntimeError(
                f"{jxl_path.name}: the file could not be read (locked by another "
                f"program, or gone?) — cannot tell whether it has a jbrd box; run again")
        if not _jb:
            _log_rejected_file(str(jxl_path), "force-transcode decode requires jbrd box")
            raise RuntimeError(
                f"{jxl_path.name}: force-transcode decode requires jbrd box. "
                "Use auto mode or --force-convert for lossy decode."
            )

        # A run that deletes the JXL rebuilds the JPEG all the same: that is its proof.
        if verify and overwritten and is_jxl_decode and not DELETE_SOURCE \
                and _lines_prove_same(jxl_path, final_path):
            n, total = next_count()
            logger.info(f"[{n}/{total}] SKIP (up to date: the same JPEG is there, byte for byte) "
                        f"[MD5 PASS] | {jxl_path.name}")
            return (str(jxl_path), "same", str(final_path), None)

        write_path.parent.mkdir(parents=True, exist_ok=True)

        stored_md5 = read_md5_db(jxl_path) if verify and is_jxl_decode else None

        djxl_cmd = ["djxl", str(jxl_path), str(write_path)]
        # libjxl >= 0.12: force lossless JPEG reconstruction and fail if impossible.
        # Mutually exclusive with --jpeg_quality / --pixels_to_jpeg (not used on this path).
        if is_jxl_decode and _tool_at_least("djxl", 0, 12):
            djxl_cmd.insert(1, "--reconstruct_jpeg")
        # The beside-final temp ends in ".tmp" (item 26), and djxl infers the
        # output format from the extension — say which one it is. A no-op
        # when staging supplies a real extension. With every djxl (A-055,
        # 2.31.1-dev11): 0.11 has --output_format too (only --reconstruct_jpeg
        # is 0.12's), and without it every recovery with djxl 0.11.2 failed
        # ("can't decode to the file extension '.tmp'"). The command of 0.12+
        # is unchanged.
        if is_jxl_decode:
            djxl_cmd.insert(1, "--output_format=jpeg")
        elif write_path.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            djxl_cmd.insert(1, "--output_format=png")
        output_dirty = True
        r = _run_captured(djxl_cmd, CODEC_TIMEOUT)
        repaired_copy = None
        if (r.returncode != 0 and is_jxl_decode and AUTO_REPAIR_JBRD
                and _tool_at_least("djxl", 0, 12)):
            # v2.0.0-v2.0.3 wrote XMP markers into jbrd containers, which makes
            # --reconstruct_jpeg fail. Repair a COPY (the JXL is never
            # modified) and decode from it. Healing the archive itself stays a
            # separate, deliberate step: --repair-jbrd.
            repaired_copy = _auto_repair_copy(jxl_path)
            if repaired_copy is not None:
                logger.warning(f" AUTO-REPAIR (markers stripped on a copy; the JXL "
                               f"itself is unchanged — heal the archive with "
                               f"--repair-jbrd) | {jxl_path.name}")
                try:
                    r = _run_captured(["djxl", "--reconstruct_jpeg",
                                       "--output_format=jpeg",
                                       str(repaired_copy), str(write_path)],
                                      CODEC_TIMEOUT)
                finally:
                    shutil.rmtree(repaired_copy.parent, ignore_errors=True)
        if r.returncode != 0:
            hint = ""
            if is_jxl_decode and _tool_at_least("djxl", 0, 12):
                hint = (" | jbrd reconstruction failed — if this JXL was written by "
                        "v2.0.0-v2.0.3, its toolkit XMP markers are the likely cause. "
                        "Safest: copy the file and run --repair-jbrd on the copy (it "
                        "only replaces a file when the repair provably reconstructs). "
                        "Or re-run with --auto-repair-jbrd to decode from a repaired "
                        "copy without touching the JXL at all")
            raise RuntimeError(f"djxl: {_stderr_tail(r.stderr)}{hint}")

        # Validate the decoded output itself (rc=0 does not guarantee a
        # well-formed file). The MD5 comparison below is an even stronger
        # check, but only runs when a checksum was stored. When the
        # structural check fails, a REAL md5 match against the stored
        # original's hash may still accept the file: a JPEG with a large
        # appended trailer (Motion Photo) is complete and bit-exact even
        # where a structural heuristic refuses it, and the decode path was
        # rejecting exactly such files AFTER the encoder had already deleted
        # the source (2026-09-21 audit, item 2). Fail-closed: only an actual
        # md5_of_file comparison shortcuts the structural check — never a
        # missing/failed one.
        _structural_ok = _verify_file_integrity(write_path)
        _recovered_md5 = None
        if not _structural_ok and verify and stored_md5 is not None:
            try:
                _recovered_md5 = md5_of_file(write_path)
            except OSError:
                _recovered_md5 = None
            if _recovered_md5 == stored_md5:
                _structural_ok = True
        if not _structural_ok:
            raise RuntimeError("djxl returned 0 but the output failed the integrity check")

        n, total = next_count()
        # The JPEG that is there may be the very one this JXL gives back: the
        # person's original. It stays as it is, dates and all. Replaced by its own
        # bytes it was a new file, newer than the JXL, and the next sync of the
        # archive made that JXL again from it: two jobs taking turns for ever.
        same = overwritten and _same_file_there(write_path, final_path)
        _ok = "SKIP (up to date: the same JPEG is there, byte for byte)" if same else "OK"

        # result[3] carries "md5 verified this run" for the delete gate:
        # the source may only be deleted without djxl>=0.12's authoritative
        # --reconstruct_jpeg when the MD5 comparison actually ran AND passed.
        md5_verified = None
        if verify:
            if repaired_copy is not None:
                # The repaired copy reconstructs a JPEG with identical image
                # data but re-serialized XMP — its md5 is not the original
                # JPEG's BY DESIGN, so comparing would fail a good decode.
                logger.info(f"[{n}/{total}] {_ok} [auto-repaired copy; image data identical, "
                            f"metadata bytes differ from the original JPEG] | {jxl_path.name}")
            elif stored_md5 is None:
                logger.warning(f"[{n}/{total}] OK (no MD5 stored) | {jxl_path.name}")
            else:
                # Reuse the hash the structural-check fallback may already
                # have computed (item 2) instead of reading the file again.
                recovered_md5 = (_recovered_md5 if _recovered_md5 is not None
                                 else md5_of_file(write_path))
                if recovered_md5 == stored_md5:
                    md5_verified = True
                    logger.info(f"[{n}/{total}] {_ok} [MD5 PASS] | {jxl_path.name}")
                elif _line_is_the_jxls_own_md5(jxl_path, stored_md5):
                    # A-056: another program's checksums.md5 — no line of
                    # ours. As without one: OK, nothing proven (the archive
                    # is kept by the delete gate, #733).
                    logger.warning(f"[{n}/{total}] OK (no MD5 stored) | {jxl_path.name}")
                else:
                    # Verification failed: delete the bad output so a re-run is
                    # not skipped by should_process seeing the file exists.
                    try:
                        write_path.unlink(missing_ok=True)
                    except OSError:
                        pass
                    logger.error(f"[{n}/{total}] MD5 FAIL (output deleted) | {jxl_path.name}")
                    return (str(jxl_path), "md5_fail", str(final_path), None)
        else:
            logger.info(f"[{n}/{total}] {_ok} | {jxl_path.name} -> {final_path.name}")

        if same:
            write_path.unlink(missing_ok=True)
        elif _promote_local:
            # Atomic same-folder swap: the final name only ever names a
            # verified, complete file (MD5-verified when a hash was stored).
            _swap_into_place(write_path, final_path)

        status = "same" if same else "reconvert" if overwritten else "ok"
        if repaired_copy is not None:
            _auto_repaired.add(str(jxl_path))
        return (str(jxl_path), status, str(final_path), md5_verified)
    except Exception as e:
        # Remove any partial output produced by THIS run (identity-checked) so
        # the next run does not mistake it for a completed conversion — but
        # never a good pre-existing file the codec never touched.
        if output_dirty:
            _delete_partial_if_written(write_path, final_path, _pre_identity)
        n, total = next_count()
        logger.error(f"[{n}/{total}] ERROR | {jxl_path.name} | {e}")
        # Was the disk the real cause? The codec exits 0 while writing a
        # truncated file when the volume is full, so this arrives as an
        # integrity failure with nothing pointing at the drive.
        try:
            _need = jxl_path.stat().st_size
        except OSError:
            _need = 0
        _abort_if_disk_full(write_path.parent, _need)
        return (str(jxl_path), "error", str(e), None)

_capture_output_identity = _common._capture_output_identity


_delete_partial_if_written = _common._delete_partial_if_written


def _jxl_reconstruct_md5(jxl_path: Path) -> Optional[str]:
    """MD5 of the JPEG `djxl --reconstruct_jpeg` rebuilds from this JXL, or
    None when the reconstruction fails, is empty, or cannot run (djxl < 0.12).

    Does NOT compare against any original: it answers "is the original JPEG
    recoverable at all, and what are its bytes", which is what the
    --repair-jbrd audit needs when the original may already be gone.

    The JPEG is rebuilt into memory (_jxl_rebuilt_jpeg), never a temp file.
    """
    data = _jxl_rebuilt_jpeg(jxl_path)
    return hashlib.md5(data).hexdigest() if data else None


def _jxl_rebuilt_jpeg(jxl_path: Path) -> Optional[bytes]:
    """The bytes of the JPEG `djxl --reconstruct_jpeg` rebuilds from this JXL,
    written to stdout and read into memory (#679: it used to go to a temp
    file and be read back — the whole JPEG written once more per delete), or
    None when the reconstruction fails, is empty or cannot run (djxl < 0.12).
    djxl 0.12 and 0.13 give the same bytes on stdout as in a file."""
    if not _tool_at_least("djxl", 0, 12):
        return None
    try:
        r = _run_to_memory(["djxl", "--reconstruct_jpeg", str(jxl_path), "-",
                            "--output_format=jpeg"], CODEC_TIMEOUT)
    except Exception:
        return None
    if r.returncode != 0 or not r.stdout:
        return None
    return r.stdout


def _jxl_reconstruct_ok(jxl_path: Path) -> bool:
    """True iff `djxl --reconstruct_jpeg` succeeds and yields a non-empty JPEG."""
    return _jxl_reconstruct_md5(jxl_path) is not None


def _jxl_reconstructs_to(jxl_path: Path, jpeg_path: Path) -> bool:
    """True iff `djxl --reconstruct_jpeg` on the JXL reproduces EXACTLY the
    bytes of `jpeg_path`.

    This is the REAL recovery gate for jbrd-carrying JXLs. Structural
    integrity + the presence of a jbrd box are not enough: v2.0.0-v2.0.3 wrote
    XMP provenance markers into jbrd containers, which makes
    --reconstruct_jpeg fail for any source JPEG that already had XMP — and
    the old delete gate (jbrd present + integrity OK + MD5 recorded) certified
    exactly such files, so --delete-source destroyed originals that could no
    longer be recovered bit-exactly.

    Unlike _jxl_binds_to_archived_jpeg there is NO self-hash shortcut: a
    self-hash only proves the JXL is the file this run wrote, not that it
    still reconstructs. Every check that cannot run (djxl < 0.12, tool error,
    empty reconstruction) returns False: this guards an irreversible delete,
    so it fails CLOSED.
    """
    data = _jxl_rebuilt_jpeg(jxl_path)
    if not data:
        # A proof that could not run is not a proof.
        return False
    try:
        same = hashlib.md5(data).hexdigest() == md5_of_file(jpeg_path)
    except Exception:
        return False
    if same and _ASIDE:
        # What was proven, for the JPEG that is held when it leaves.
        _ASIDE.setdefault("rebuilt", {})[_common._np_key(jpeg_path)] = hashlib.sha256(
            data).hexdigest()
    return same


def _adopt_reconstructed_archive(src_path: Path, jxl_path: Path,
                                 dry_run: bool = False) -> bool:
    """Adopt a jbrd JXL that has NO checksums.md5 line but that
    `djxl --reconstruct_jpeg` turns back into exactly src_path's bytes (#556).

    Such a file is that JPEG's archive, written by a run that stopped after the
    JXL reached its folder and before its checksum lines did (killed, Ctrl+C,
    a power cut), or with --no-md5. The reconstruction proves more than the
    line itself would, so the lines (source md5, JXL self-hash) are written now
    and the caller treats the pair as archived. False, and nothing written,
    when it does not reconstruct, cannot be checked (djxl < 0.12 — and a dry
    run, which runs no subprocess), STORE_MD5 is off, or the line could not be
    recorded (the db lock): the caller then fails closed as before.
    """
    # A box that cannot be read (None) proves nothing either: not adopted.
    if dry_run or not STORE_MD5 or _jbrd_box_state(jxl_path) is not True:
        return False
    # Hashed before AND after the reconstruction: a file rewritten while it
    # was being checked must not get a line for bytes nobody compared.
    try:
        src_md5, jxl_md5 = md5_of_file(src_path), md5_of_file(jxl_path)
    except OSError:
        return False
    if not _jxl_reconstructs_to(jxl_path, src_path):
        return False
    try:
        if md5_of_file(src_path) != src_md5 or md5_of_file(jxl_path) != jxl_md5:
            return False
        store_md5_db(jxl_path, src_md5)
        store_jxl_self_hash_db(jxl_path, jxl_md5)
    except OSError as e:
        logger.warning(f" could not record the checksum of {jxl_path.name} ({e})")
        return False
    if read_md5_db(jxl_path) is None:
        return False
    logger.info(f" ADOPTED {jxl_path.name}: an earlier run wrote it but stopped before "
                f"recording its checksum; djxl --reconstruct_jpeg gives {src_path.name} "
                f"back from it byte for byte")
    return True


def _jxl_binds_to_archived_jpeg(jxl_path: Path, archived_jpeg: Path,
                                stored_jpeg_md5: Optional[str]) -> bool:
    """Prove the JXL on disk is the file the archived JPEG came from.

    The plain provenance check (stored JPEG md5 == md5 of the JPEG on disk)
    is NAME-keyed: the stored hash was filed under the JXL's name, so if
    photo.jxl is REPLACED by a different same-named JXL, the old JPEG still
    matches the stored hash and the replacement sails through both decode
    gates — and --delete-source then destroys a JXL that was never archived.

    This check binds the gate to the JXL's CONTENT instead, two ways:

      1. Self-hash (databases written by this version or later): the encoder
         stores the JXL's own md5 under "<name>.jxl-md5". Comparing it against
         the current file is an exact identity proof, no decode needed.
      2. Legacy databases (no self-hash line): fall back to
         djxl --reconstruct_jpeg into a temp file and compare the
         reconstruction against the archived JPEG (and the stored hash when
         one exists). A match proves THIS JXL really reconstructs to the
         archived JPEG.

    Either check failing — or being UNAVAILABLE (djxl<0.12 has no
    --reconstruct_jpeg, the tool errored, the reconstruction is empty) —
    returns False: this guards an irreversible delete, so it fails CLOSED.

    A self-hash line that names OTHER bytes is not the end (rc8, Fable's S4):
    a rewrite whose new line could not be filed (--repair-jbrd with
    checksums.md5 held by another program, a kill between the swap and the
    line) left the old one, and the archive read as "swapped" on every run.
    The reconstruction decides then — the stronger proof; --repair-jbrd
    re-files such a line.
    """
    self_hash = read_jxl_self_hash_db(jxl_path)
    if self_hash is not None:
        # The hash read itself (locked file, vanished mid-gate) must not
        # escape this function: an exception here would kill the whole run
        # instead of failing THIS proof closed (item 23 — md5_of_file was
        # outside the try that shields the rest of the checks).
        try:
            if md5_of_file(jxl_path) == self_hash:
                return True
        except OSError:
            return False
        logger.info(f" the self-hash line of {jxl_path.name} names other bytes (a rewrite "
                    f"whose line was not filed?) — proven by a reconstruction instead")
    if not _tool_at_least("djxl", 0, 12):
        logger.debug(f" content-binding unavailable (legacy db, djxl<0.12) | {jxl_path.name}")
        return False
    fd, tmp_name = _common._new_file_in(TEMP_DIR or tempfile.gettempdir(), "jxlbind_", ".jpg")
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        r = _run_captured(
            ["djxl", "--reconstruct_jpeg", str(jxl_path), str(tmp)],
            CODEC_TIMEOUT)
        if r.returncode != 0 or not tmp.exists() or tmp.stat().st_size == 0:
            return False
        rec_md5 = md5_of_file(tmp)
        if stored_jpeg_md5 is not None and rec_md5 != stored_jpeg_md5:
            return False
        return rec_md5 == md5_of_file(archived_jpeg)
    except Exception:
        # A proof that could not run is not a proof.
        return False
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def _strip_provenance_markers(jxl_path: Path, info: dict):
    """Remove the jxlphoto-src/srcsum tokens this toolkit wrote into
    XMP-dc:Relation of `jxl_path`. Returns None on success, else the reason.

    These markers were appended with `+=`, so any values the source JPEG
    already had in dc:Relation survive; only our two tokens are removed.
    EVERY marker value is removed, not just the last one: a file written
    through more than one pass can hold several pairs, and stripping only one
    left the reconstruction broken and the file reported STILL BROKEN though
    it was repairable. exiftool refuses some files over a "[minor]" metadata
    oddity (seen on JPEGs whose Exif references a Brotli directory): the edit
    is retried with -m, and the exit code is CHECKED -- an edit that did not
    happen must never be reported as "markers stripped", and the post-check
    asserts NO jxlphoto-src/srcsum token remains. reorder_jxl_boxes runs
    afterwards because every exiftool edit re-appends its boxes after the
    codestream (bug #134's class).
    """
    srcs, srcsums = [], []
    if info.get("src") or info.get("srcsum"):
        # `info` proves the file carries markers (read by _read_source_markers_batch,
        # which keeps only the LAST of each); read EVERY value so a file with
        # more than one pair is fully stripped.
        srcs, srcsums = _read_all_source_marker_values(jxl_path)
        if not (srcs or srcsums):
            # A read failure (empty) falls back to the values the caller already
            # read, so a strip attempt still happens; the reconstruction test in
            # _strip_markers_proving_repair is the proof either way.
            if info.get("src"):
                srcs = [info["src"]]
            if info.get("srcsum"):
                srcsums = [info["srcsum"]]
    if not (srcs or srcsums):
        return "no toolkit markers to remove"
    lines = ["-overwrite_original"]
    # One -= per DISTINCT value: -TAG-=VAL already removes every copy of the
    # same value, but a second pair with a DIFFERENT id needs its own removal.
    for value in dict.fromkeys(srcs):
        lines.append("-XMP-dc:Relation-=" + SRC_PREFIX + value)
    for value in dict.fromkeys(srcsums):
        lines.append("-XMP-dc:Relation-=" + SRCSUM_PREFIX + value)
    last_err = ""
    for extra in ([], ["-m"]):
        try:
            r = _run_exiftool_argfile(extra + lines + [str(jxl_path)], timeout=EXIFTOOL_TIMEOUT)
        except Exception as e:
            last_err = str(e)
            continue
        if r.returncode == 0:
            break
        last_err = _stderr_tail(r.stderr or r.stdout or f"rc={r.returncode}")
    else:
        return f"exiftool could not edit the file ({last_err})"
    after_srcs, after_srcsums = _read_all_source_marker_values(jxl_path)
    if after_srcs or after_srcsums:
        return "exiftool reported success but the markers are still there"
    reorder_jxl_boxes(jxl_path)
    return None


def _strip_markers_proving_repair(jxl_path: Path, tmp: Path):
    """(rec_md5, detail) — copy jxl_path to tmp, strip the toolkit's provenance
    markers ON THE COPY and retest reconstruction. (None, why) when the copy
    still does not reconstruct. jxl_path itself is never touched; the caller
    owns tmp's cleanup. _common._NotKnown when a program gave no answer: that is
    neither. _common._LeftAlone when the copy is not proven to hold the same
    picture."""
    if _common._jxl_whole(jxl_path) is False:       # (ExifTool cannot write into a cut one)
        raise _common._LeftAlone("damaged", _DAMAGED)
    info = (_read_source_markers_batch([jxl_path]).get(str(jxl_path))
            or {"src": None, "srcsum": None})
    if not (info.get("src") or info.get("srcsum")):
        srcs, srcsums = _marks_of(jxl_path)     # (a batch that failed says "none" too)
        if not (srcs or srcsums):
            return None, "reconstruction fails and there are no toolkit markers to remove"
        info = {"src": (srcs or [None])[-1], "srcsum": (srcsums or [None])[-1]}
    rec_md5 = _copy_without_marks(jxl_path, tmp, info)
    if rec_md5 is None:
        return None, ("markers removed on a copy, but the reconstruction "
                      "still fails; the file was left untouched")
    return rec_md5, "markers removable; reconstruction then succeeds"


def _copy_without_marks(jxl_path, copy, info) -> "str | None":
    """Write `copy`, `jxl_path` without our marks (`info`: the values read), and ask it
    for its JPEG: the MD5, None when it gives none. **What keeps the copy from being
    made or asked is no "none"**: _common._NotKnown, _LeftAlone, OSError."""
    if _common._holds_signature_box(jxl_path):
        raise _common._LeftAlone("signed", "it may hold a signature (C2PA), which any change "
                                           "would break — left as it is")
    _writable_copy(jxl_path, copy)
    why = _strip_provenance_markers(copy, info)
    if why is not None:
        if "no space left" in why.lower() or "disk full" in why.lower():
            raise _common._LeftAlone("full", f"{why}; the file was left untouched")
        raise _common._NotKnown("tool", f"{why}; the file was left untouched")
    if any(_marks_of(copy)):
        raise _common._NotKnown("tool", "ExifTool did not take the markers out of a copy")
    why = _not_the_same_photo(jxl_path, copy)
    if why:
        raise _common._LeftAlone("proof", f"{why}; the file was left untouched")
    return _with_room(lambda: _until_two_agree(copy))


def _writable_copy(jxl_path, tmp) -> None:
    """copy2, but a read-only file's copy can be edited, and removed again."""
    shutil.copy2(str(jxl_path), str(tmp))
    if not os.access(tmp, os.W_OK):
        os.chmod(tmp, 0o600)


def _not_the_same_photo(jxl_path, copy) -> "str | None":
    """Why `copy`, the JXL without our marks, is not proven to hold the picture of
    `jxl_path`, or None: the image data, the jbrd box and the EXIF must be the same
    bytes, and its boxes whole."""
    old = _parse_jxl_boxes(jxl_path.read_bytes())
    new = _parse_jxl_boxes(copy.read_bytes())
    if old is None or new is None or not _verify_file_integrity(copy):
        return "the edited copy is not a whole JXL"
    if _codestream_and_jbrd(new) != _codestream_and_jbrd(old):
        return "the image data or the jbrd box changed in the edited copy"
    if _common._exif_boxes_of(copy) != _common._exif_boxes_of(jxl_path):
        return "the EXIF changed in the edited copy"
    return None


def _auto_repair_copy(jxl_path: Path):
    """A repaired COPY of a jbrd JXL whose reconstruction fails, or None.

    Used by AUTO_REPAIR_JBRD on the decode path: the repaired copy lives in
    the temp (TEMP_DIR when set, else the system temp — never beside the
    source, where a *.jxl glob would pick it up next run), the original JXL
    is never modified — healing the archive is --repair-jbrd's job. The temp
    wears a ".tmp" name (same rule as _repair_one_jbrd): if TEMP_DIR points
    INTO the archive, a hard kill must not leave an adoptable *.jxl there.
    Caller deletes the returned path's parent dir.
    """
    tmp_dir = _common._new_folder_in(TEMP_DIR or tempfile.gettempdir(), "jxl_autorepair_")
    tmp = tmp_dir / f"{jxl_path.stem}.tmp"
    try:
        rec_md5, _detail = _strip_markers_proving_repair(jxl_path, tmp)
    except Exception:
        rec_md5 = None
    if rec_md5 is None:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return None
    return tmp


_DAMAGED = "it is damaged: no whole JXL any more; look for it in your backup"


def _cannot_mend(jxl_path, expect):
    """(its os.stat, reason, words): why this file may not be replaced now, or
    "", "". Asked before a copy of it is made. `expect`: the (size, date) it must
    have still, or None."""
    st = jxl_path.stat()
    if expect is not None and (st.st_size, st.st_mtime_ns) != tuple(expect):
        return st, "changed", "the file changed meanwhile — left untouched"
    if not os.access(jxl_path, os.W_OK):
        return st, "read_only", "the file is read-only: left as it is"
    try:                                    # locked: "no line" is not known then (A-086)
        with open(jxl_path.parent / CHECKSUMS_FILENAME, "rb") as f:
            f.read(1)
    except FileNotFoundError:
        pass
    except OSError:
        return st, "lines", "its checksums.md5 cannot be read — left as it is"
    return st, "", ""


def _file_at_once(jxl_path, lines) -> bool:
    """Add these lines to checksums.md5, all or none."""
    try:
        return _append_checksum_line(jxl_path.parent / CHECKSUMS_FILENAME,
                                     "".join(f"{x}\n" for x in lines)) is not False
    except OSError:
        return False


def _take_back(jxl_path, added) -> bool:
    """Take these lines, filed for a swap that did not come, out of checksums.md5 again:
    the last one of each. (Another run may have filed the same for its own.) False
    when that could not be done."""
    def rest(taken):
        taken = list(taken)
        for line in added:
            want = line.split(None, 1)
            for i in range(len(taken) - 1, -1, -1):
                if taken[i].split(None, 1) == want:
                    del taken[i]
                    break
        return "".join(f"{x}\n" for x in taken)
    db = jxl_path.parent / CHECKSUMS_FILENAME
    try:
        return _checksums_patiently(db, lambda: _append_checksum_line(
            db, rest, _names_of_lines(jxl_path), [])) is not False
    except OSError:
        return False


def _no_swap(jxl_path, added, words) -> str:
    """After a swap that did not come: its lines go, or `words` say that they stay."""
    if not added or _take_back(jxl_path, added):
        return words
    return f"{words}; checksums.md5 now holds lines of a copy that never took its place"


def _repair_one_jbrd(jxl_path: Path, dry_run: bool, expect=None, note=None):
    """(state, detail) for one JXL whose reconstruction fails: "repaired" /
    "repairable" / "broken", and "unknown" when a program gave no answer (nothing
    is written then). `expect`: _cannot_mend's. `note`, a dict, gets the "reason"
    (the codes above ORDER_LIST_KIND, common) and, repaired, the "md5" of the JPEG,
    "original" (is it the one the lines named before? None: nobody can tell) and
    the "stat" (size, date) of the new file.

    The repair runs on a COPY next to the original and replaces it only when
    the copy provably reconstructs: a failed attempt leaves the original
    byte-for-byte untouched (editing the archive in place kept the edit even
    when the reconstruction still failed). A dry run does the same work on
    the copy and throws it away, so "WOULD REPAIR" is a tested prediction,
    not a guess from the presence of the markers.

    After a real repair the checksums.md5 lines for this name are refreshed:
    the reconstructed JPEG's md5 (the stored one is the ORIGINAL JPEG's, which
    can differ in its re-serialized XMP bytes -- the image data is identical), that
    one's under JPEG_BEFORE_SUFFIX when they differ, and the JXL's new self-hash.
    Without that every later lossless decode failed its MD5 verification and the
    delete gates refused the file forever.
    """
    # .tmp, not .jxl: a crash between here and the finally would otherwise
    # leave a *.jxl next to the source that the next recursive scan treats as
    # input. djxl/exiftool read content, not extensions. On a DRY RUN the
    # copy goes to TEMP_DIR instead (like _jxl_reconstruct_md5's decode
    # temp): the audit promised "nothing is written", and beside-the-source
    # writes fail outright on read-only media — the audit marked every file
    # there STILL BROKEN (2026-09-21 audit, item 27). Same `.tmp` suffix.
    note = {} if note is None else note
    filed = []

    def left(reason, words):
        note["reason"] = reason
        return "broken", _no_swap(jxl_path, filed, words)
    if dry_run:
        _dry_dir = Path(TEMP_DIR) if TEMP_DIR else Path(tempfile.gettempdir())
        _dry_dir.mkdir(parents=True, exist_ok=True)
        tmp = _dry_dir / f"{uuid.uuid4().hex}_repair_{jxl_path.stem}.tmp"
    else:
        tmp = jxl_path.parent / f"{uuid.uuid4().hex}_repair_{jxl_path.stem}.tmp"
    try:
        st, reason, words = _cannot_mend(jxl_path, expect)
        if reason and not dry_run:
            return left(reason, words)
        rec_md5, detail = _strip_markers_proving_repair(jxl_path, tmp)
        if rec_md5 is None:
            return left("broken", detail)
        if dry_run:
            return "repairable", detail + (f"; but a real run would leave it: {words}"
                                           if reason else "")
        if _changed_since(jxl_path, st):
            return left("changed", "the file changed while it was being repaired (another "
                                   "run?) — left untouched; run --repair-jbrd again")
        facts = _common._windows_facts(jxl_path)
        # #1115: on the disk before the only copy goes, and before the lines
        # below name its bytes (A-086).
        if not _flush_to_disk(tmp):
            return left("full", "the repaired copy could not be flushed to the disk — the file "
                                "was left as it was; run --repair-jbrd again")
        # The archive keeps its date, like the relayout (#580): exiftool
        # stamped the copy with "now", and a sync run compares this mtime
        # with its source's.
        os.utime(str(tmp), ns=(st.st_atime_ns, st.st_mtime_ns))
        # A-086: the lines go in BEFORE the swap. Filed after it, a db held by
        # another program left the repaired file under the OLD JPEG's line:
        # every later audit said REBUILDS ANOTHER JPEG and no run could fix
        # it. A line that cannot be written now leaves the file as it was —
        # still broken, and repaired by the next run. (Lines filed for a swap
        # that then fails name bytes that never arrived: the next repair
        # files them again, the newest line wins.)
        has_lines = (read_md5_db(jxl_path) is not None
                     or read_jxl_self_hash_db(jxl_path) is not None)
        named = _jpeg_named(jxl_path)
        original = None if named is None else named == rec_md5
        if has_lines:
            _new = [f"{rec_md5}  {jxl_path.name}"]
            if not original:
                _new.append(f"{named or _NOBODY_KNOWS}  {jxl_path.name}{JPEG_BEFORE_SUFFIX}")
            _new.append(f"{md5_of_file(tmp)}  {jxl_path.name}{JXL_SELF_HASH_SUFFIX}")
            if not _file_at_once(jxl_path, _new):
                return left("lines", "its checksums.md5 lines could NOT be updated (held by "
                                     "another program?) — the file was left as it was; run "
                                     "--repair-jbrd again")
            filed = _new
        if _changed_since(jxl_path, st):        # right before the swap
            return left("changed", "the file changed while it was being repaired (another "
                                   "run?) — left untouched; run --repair-jbrd again")
        note.update(reason="", md5=rec_md5, original=original, stat=_stat_identity(tmp))
        os.replace(str(tmp), str(jxl_path))
        filed = []
        _common._set_windows_facts(jxl_path, facts)
        if has_lines:
            return "repaired", ("checksums.md5 updated for the repaired file"
                                + ("; the MD5 of the JPEG it named before is kept there under "
                                   f"{jxl_path.name}{JPEG_BEFORE_SUFFIX}" if original is False else ""))
        return "repaired", "no checksums.md5 entry to update"
    except _common._NotKnown as e:
        note["reason"] = e.reason
        return "unknown", str(e)
    except _common._LeftAlone as e:
        return left(e.reason, str(e))
    except OSError as e:
        known = _common._refusal_of(e)
        if known is None:
            raise
        return left(*known)
    finally:
        _common._unlink_own_temp(tmp)


_JXL_SIGNATURE = b"\x00\x00\x00\x0cJXL \r\n\x87\n"
_METADATA_TYPES = (b"Exif", b"xml ")


def _parse_jxl_boxes(data: bytes):
    """[(type, header, payload)] of a JXL container held in memory, or None
    when it is not a container or a box is truncated or malformed."""
    if data[:12] != _JXL_SIGNATURE:
        return None
    boxes, i, n = [], 0, len(data)
    while i < n:
        if i + 8 > n:
            return None
        size, typ, hdr = int.from_bytes(data[i:i + 4], "big"), data[i + 4:i + 8], 8
        if size == 1:
            if i + 16 > n:
                return None
            size, hdr = int.from_bytes(data[i + 8:i + 16], "big"), 16
        elif size == 0:
            size = n - i
        if size < hdr or i + size > n:
            return None
        boxes.append((typ, data[i:i + hdr], data[i + hdr:i + size]))
        i += size
    return boxes


def _irfanview_layout_problem(jxl_path: Path) -> Optional[str]:
    """Why IrfanView would show no EXIF for this JXL, when the repair can mend
    that, or None (_exif_place, common: the one rule). None too for a file
    without EXIF, with a damaged or a doubled one, or that cannot be read:
    the repair then leaves it alone."""
    state, why = _common._exif_place(jxl_path)
    return why if state in ("compressed", "behind", "offset") else None


def _codestream_and_jbrd(boxes):
    """(codestream bytes, jbrd payload) of parsed boxes: what the repair of
    the metadata layout must leave byte-identical."""
    cs = b"".join(p for t, _h, p in boxes if t in (b"jxlc", b"jxlp"))
    jb = b"".join(p for t, _h, p in boxes if t == b"jbrd")
    return cs, jb


def _plain_metadata_copy(jxl_path: Path, tmp: Path, work: Path, jpeg=None):
    """(rec_md5, detail): write to `tmp` a copy of the jbrd JXL `jxl_path`
    whose Exif/XMP boxes are plain and placed where IrfanView reads them.
    (None, why) when that cannot be done and proven; jxl_path is never
    touched, the caller owns tmp. _common._NotKnown when a program gave no
    answer. `jpeg`: the MD5 of the JPEG it gave when it was asked before.

    The plain boxes come from cjxl itself: the JPEG is rebuilt
    (djxl --reconstruct_jpeg) and encoded again with --compress_boxes=0; its
    Exif/xml boxes replace the brob ones, one for one, and everything else
    keeps its bytes. The codestream and the jbrd box must come out
    byte-identical, and the copy must rebuild the very same JPEG (MD5)."""
    data = jxl_path.read_bytes()
    boxes = _parse_jxl_boxes(data)
    if boxes is None:
        return None, "unreadable container"
    rec_jpg, fresh_jxl = work / "rebuilt.jpg", work / "plain.jxl"
    rebuilt, why = _ask_for_jpeg_itself(jxl_path)
    if rebuilt is None and why != "no":
        raise _common._NotKnown(why)
    if rebuilt is None and jpeg is None:
        return None, "the JPEG could not be rebuilt"
    rec_md5 = rebuilt and hashlib.md5(rebuilt).hexdigest()
    if jpeg is not None and rec_md5 != jpeg:
        raise _common._NotKnown("differs")
    rec_jpg.write_bytes(rebuilt)
    rebuilt = None
    try:
        r = _run_captured(["cjxl", str(rec_jpg), str(fresh_jxl), "--lossless_jpeg=1",
                           "--effort", "1"] + _PLAIN_BOXES_FLAG, CODEC_TIMEOUT)
    except (OSError, subprocess.SubprocessError, MemoryError) as e:
        raise _common._NotKnown("tool", f"cjxl gave no answer ({e})") from None
    fresh = _parse_jxl_boxes(fresh_jxl.read_bytes()) if r.returncode == 0 and fresh_jxl.exists() else None
    if fresh is None:
        raise _common._NotKnown("tool", f"cjxl could not re-read the JPEG "
                                        f"({_stderr_tail(r.stderr)})")
    plain = {k: [b for b in fresh if b[0] == k] for k in _METADATA_TYPES}
    used = {k: 0 for k in _METADATA_TYPES}
    out = []
    for typ, hdr, payload in boxes:
        kind = payload[:4] if typ == b"brob" else None
        if kind in _METADATA_TYPES:
            if used[kind] >= len(plain[kind]):
                return None, "cjxl wrote fewer metadata boxes than the file holds"
            box = plain[kind][used[kind]]
            used[kind] += 1
            out.append(box[1] + box[2])
        else:
            out.append(hdr + payload)
    tmp.write_bytes(b"".join(out))
    reorder_jxl_boxes(tmp)      # Exif first, all metadata before the codestream
    new_boxes = _parse_jxl_boxes(tmp.read_bytes())
    if new_boxes is None or _codestream_and_jbrd(new_boxes) != _codestream_and_jbrd(boxes):
        return None, "the image data or the jbrd box would change"
    if not _verify_file_integrity(tmp):
        return None, "the rewritten copy failed the integrity check"
    _state, _why = _common._exif_place(tmp)
    if _state != "shown":
        return None, f"IrfanView would not show it in the rewritten copy either ({_why})"
    if _ask_twice(tmp, rec_md5) != ("yes", rec_md5):
        return None, "the rewritten copy does not rebuild the same JPEG"
    return rec_md5, "EXIF readable by IrfanView"


def _relayout_one_jbrd(jxl_path: Path, dry_run: bool, problem: str, expect=None, note=None,
                       jpeg=None):
    """(state, detail) — fix the metadata layout of a jbrd JXL that
    reconstructs fine but shows IrfanView no EXIF (#562). state: "relaid" /
    "would_relay" / "failed" / "unknown" (a program gave no answer: nothing is
    written). `expect`, `note`: as _repair_one_jbrd; `jpeg`: the MD5 of the JPEG
    it gave a moment ago. Same rules as _repair_one_jbrd: the work is
    done on a copy (beside the file, in TEMP_DIR on a dry run), proven, and
    swapped in with os.replace only if the file did not change meanwhile.
    The file keeps its modified date; when checksums.md5 has lines for it,
    the JXL's new self-hash is appended (the JPEG's line stays valid: the
    rebuilt JPEG is the same)."""
    _dir = Path(TEMP_DIR) if TEMP_DIR else Path(tempfile.gettempdir())
    if dry_run:
        _dir.mkdir(parents=True, exist_ok=True)
        tmp = _dir / f"{uuid.uuid4().hex}_repair_{jxl_path.stem}.tmp"
    else:
        tmp = jxl_path.parent / f"{uuid.uuid4().hex}_repair_{jxl_path.stem}.tmp"
    note = {} if note is None else note
    filed = []

    def left(reason, words):
        note["reason"] = reason
        return "failed", f"{problem}: {_no_swap(jxl_path, filed, words)}"
    work = _common._new_folder_in(TEMP_DIR or tempfile.gettempdir(), "jxl_relayout_")
    try:
        st, reason, words = _cannot_mend(jxl_path, expect)
        if reason:
            return left(reason, words)
        if _common._holds_signature_box(jxl_path):
            return left("signed", "it may hold a signature (C2PA), which any change would "
                                  "break — left as it is")
        rec_md5, detail = _with_room(lambda: _plain_metadata_copy(jxl_path, tmp, work, jpeg))
        if rec_md5 is None:
            return left("proof", f"{detail}; the file was left untouched")
        if dry_run:
            return "would_relay", problem
        facts = _common._windows_facts(jxl_path)
        if not _flush_to_disk(tmp):         # #1115, as the repair
            return left("full", "the rewritten copy could not be flushed to the "
                                "disk — left untouched")
        os.utime(str(tmp), ns=(st.st_atime_ns, st.st_mtime_ns))
        if _changed_since(jxl_path, st):
            return left("changed", "the file changed meanwhile (another run?) "
                                   "— left untouched")
        # The self-hash line BEFORE the swap (A-086's rule, as the repair):
        # one that cannot be written leaves the file as it was.
        line = read_md5_db(jxl_path)
        has_lines = line is not None or read_jxl_self_hash_db(jxl_path) is not None
        if has_lines:
            _new = [f"{md5_of_file(tmp)}  {jxl_path.name}{JXL_SELF_HASH_SUFFIX}"]
            if line and line.lower() != rec_md5 and _line_is_the_jxls_own_md5(jxl_path, line):
                # A list made by md5sum: its line would name nothing any more, and the
                # archive read as another JPEG's. Its JPEG came back a moment ago.
                _new[:0] = [f"{rec_md5}  {jxl_path.name}",
                            f"{_NOBODY_KNOWS}  {jxl_path.name}{JPEG_BEFORE_SUFFIX}"]
            if not _file_at_once(jxl_path, _new):
                return left("lines", "its self-hash line in checksums.md5 could "
                                     "NOT be updated (held by another program?) — left "
                                     "untouched")
            filed = _new
            if _changed_since(jxl_path, st):
                return left("changed", "the file changed meanwhile (another run?) "
                                       "— left untouched")
        os.replace(str(tmp), str(jxl_path))
        filed = []
        _common._set_windows_facts(jxl_path, facts)
        note["reason"] = ""
        if has_lines:
            return "relaid", f"{problem}; its self-hash line in checksums.md5 updated"
        return "relaid", problem
    except _common._NotKnown as e:
        note["reason"] = e.reason
        return "unknown", f"{problem}: {e}; the file was left untouched"
    except OSError as e:
        known = _common._refusal_of(e)
        if known is None:
            raise
        return left(*known)
    finally:
        shutil.rmtree(work, ignore_errors=True)
        _common._unlink_own_temp(tmp)


# ---------------------------------------------------------------------------
# --repair-jbrd --dry-run --answer OUT: the audit's answer file by file, for a
# program (jxl-photo's window). JSON lines, each on the disk as soon as it is
# known, so what was looked at stays whenever the audit is stopped:
#
#   {"kind": ANSWER_KIND, "format": 1, "version", "root", "files": how many,
#    "folders_unread": [folders that could not be listed]}
#   {"path", "size", "date" (st_mtime_ns), "state", "reason", "jpeg", "irfanview"}
#   {"over": true, "exit": the exit code}          (missing: it did not end)
#
# state     | reason       | means
# same      |              | gives back the JPEG its checksums.md5 line names
# back      | no_line      | gives a JPEG back; no line says which one it was
#           | mended       | the old marks were taken out of it, and the JPEG is another than
#           |              | its line named before (the same picture; JPEG_BEFORE_SUFFIX)
# mendable  | marks        | fails; with the toolkit's old marks removed it works
# broken    | no_marks     | fails, and there is nothing of ours to remove
#           | still_fails  | fails without the marks too
#           | signed       | fails, has our marks, and may hold a signature: left alone
#           | no_jxl       | no JXL any more, but its line names the JPEG it held
# another   | line         | gives back another JPEG than its line names
# differs   | no_yes       | asked twice, it failed once and worked once
#           | two_jpegs    | asked twice, it gave two different JPEGs
# damaged   | no_jxl       | no whole JXL, and nothing says it ever held a JPEG
#           | cut          | fails, has our marks, and is no whole JXL: nothing here can mend it
# unread    | gone, open, changed, tool, memory, lines, old_djxl | cannot be told now
# cloud     |              | waits in the cloud (OneDrive...): a look would download it; left alone
# none      |              | a JXL without a JPEG inside: not asked about
#
# "jpeg": the MD5 of the JPEG that came back. "irfanview": "fix", "stays" or
# "unknown" (a program gave no answer) when it hides its EXIF from IrfanView. "read_only": true, or not there.
# "marks" and "jpeg_beside" of one with a JPEG in it: as above ORDER_LIST_KIND. The first line
# also names "leftovers" whose JXL is gone (_lone_leftover, common). **Every "no" is asked a second time, from the
# disk and not from Windows' memory, before it is written**: a computer with bad
# memory calls good files damaged. A tool that did not run or found no room in
# memory, a file that cannot be read or changed meanwhile, and a Ctrl+C are never
# a "no". A line that holds no MD5 (torn, or of another program) names no JPEG.
ANSWER_KIND = "jxl-photo jpeg audit"


def _answer_out_problem(out):
    """Why the audit may not write its answer to `out`, or None. Only an earlier
    answer is written over."""
    if not out.lower().endswith(".jsonl"):
        return f"its file must end in .jsonl: {out}"
    state = _common._path_state(out)
    if state == _common.PATH_ABSENT:
        return None if os.path.isdir(os.path.dirname(out)) else f"no such folder: {out}"
    try:
        with open(out, encoding="utf-8") as f:
            ours = json.loads(f.readline()).get("kind") == ANSWER_KIND
    except (OSError, ValueError, AttributeError, RecursionError):
        ours = False
    return None if ours else f"a file that is no earlier answer is there: {out}"


_AnswerLost = _common._AnswerLost          # the file of --answer cannot be written


class _Answer:
    """The file of --answer, or nothing at all when none is wanted."""

    def __init__(self, out, root):
        self.f, self.lock = None, threading.Lock()
        if out:
            self.f = open(out, "w", encoding="utf-8", newline="\n")    # noqa: SIM115
        self.root = root

    def __bool__(self):
        return self.f is not None

    def line(self, **d):
        """Raises _AnswerLost: an answer that cannot be written ends the audit."""
        try:
            with self.lock:
                self.f.write(json.dumps(d) + "\n")
                self.f.flush()
        except (OSError, ValueError) as e:
            raise _AnswerLost(str(e)) from None

    def begin(self, files, unread, leftovers):
        self.line(kind=ANSWER_KIND, format=1, version=TOOLKIT_VERSION,
                  root=os.path.abspath(self.root), files=len(files), folders_unread=unread,
                  leftovers=leftovers)

    def file(self, f, state, facts):
        """One file's line. facts: what the audit noted of it on the way."""
        rec = _answer_of(f, state, facts)
        if not _STOP_TOOLS:             # a tool killed by Ctrl+C says nothing about its file
            self.line(path=os.path.abspath(f), **rec)

    def close(self):
        if self.f:
            self.f.close()


def _read_from_disk_next(path) -> None:
    """Windows forgets what it holds of this file in memory: opening it unbuffered
    does that, unless somebody else has it open. Best effort."""
    if os.name != "nt":
        return
    try:
        import ctypes
        k = ctypes.WinDLL("kernel32")
        k.CreateFileW.restype = ctypes.c_void_p
        h = k.CreateFileW(_common._long_path(os.path.abspath(path)), 0x80000000, 7, None, 3, 0x20000000, None)
        if h not in (None, ctypes.c_void_p(-1).value):
            k.CloseHandle(ctypes.c_void_p(h))
    except (OSError, AttributeError, ValueError):
        pass


_only_in_cloud = _common._only_in_cloud


class _Turns:
    """Many ask djxl at a time; one that found too little memory asks alone."""

    def __init__(self):
        self.turn, self.asking, self.waiting, self.alone = threading.Condition(), 0, 0, False

    @contextlib.contextmanager
    def together(self):
        with self.turn:
            self.turn.wait_for(lambda: not self.waiting)
            self.asking += 1
        try:
            yield
        finally:
            with self.turn:
                self.asking -= 1
                self.turn.notify_all()

    @contextlib.contextmanager
    def by_itself(self):
        """From within together(): the others end what they have in hand first."""
        with self.turn:
            self.asking -= 1
            self.waiting += 1
            self.turn.notify_all()
            self.turn.wait_for(lambda: self.asking <= 0 and not self.alone)
            self.alone = True
        try:
            yield
        finally:
            with self.turn:
                self.alone = False
                self.waiting -= 1
                self.asking += 1
                self.turn.notify_all()


_TURNS = _Turns()


def _room_for_jpeg(jxl_path) -> bool:
    """Is there memory for djxl to make this JPEG again, and for those that ask at the
    same time? It needs up to 23 bytes a pixel (0.13, 6 to 101 megapixels tried)."""
    free = _common._available_commit_bytes()
    if free is None:
        return True
    pixels = _common._header_pixels(jxl_path)
    if pixels is None:                  # its head is damaged: then djxl does not come as far as the picture
        pixels = 0
    return free >= (100 * 1024 * 1024 + 30 * pixels) * (1 if _TURNS.alone else max(1, _TURNS.asking))


def _ask_for_jpeg(jxl_path):
    """_ask_for_jpeg_itself, with the MD5 of the JPEG in place of its bytes."""
    data, why = _ask_for_jpeg_itself(jxl_path)
    return (hashlib.md5(data).hexdigest(), "") if data else (None, why)


def _ask_for_jpeg_itself(jxl_path):
    """(the JPEG that comes back, ""), (None, "no"), or (None, why) when
    that was no answer: djxl did not run or did not end by itself, could not
    open the file, or had no memory for it. djxl ends with 1 for a file it cannot
    open as for a damaged one, and so does one that was ended from outside: only
    its words tell them apart. Out of memory it says the words of a damaged file
    (tried): what was free tells that. Mostly it crashes then: any odd end is taken
    for that until it was asked alone."""
    room = _room_for_jpeg(jxl_path)

    def odd():
        return None, ("tool" if getattr(_ALONE, "now", False) and room and _room_for_jpeg(jxl_path)
                      else "memory")
    try:
        r = _run_to_memory(["djxl", "--reconstruct_jpeg", str(jxl_path), "-",
                            "--output_format=jpeg"], CODEC_TIMEOUT)
    except MemoryError:
        return odd()
    except (OSError, subprocess.SubprocessError) as e:
        return odd() if getattr(e, "winerror", None) in (8, 14, 1455) or getattr(
            e, "errno", None) in (errno.ENOMEM, 1455) else (None, "tool")
    if r.returncode == 0:
        return (r.stdout, "") if r.stdout else (None, "no")
    said = (r.stderr or b"").lower()
    if r.returncode not in (1, 0xC000013A) and not _STOP_TOOLS or any(
            w in said for w in (b"out of memory", b"bad_alloc", b"memory alloc")):
        return odd()
    if r.returncode != 1 or not any(w in said for w in (b"error", b"fail", b"couldn't")):
        return None, "tool"
    if b"couldn't load" in said:
        return None, "open"
    return None, "no" if room and _room_for_jpeg(jxl_path) else "memory"


_ALONE = threading.local()


def _with_room(ask):
    """ask(), and once more by itself when it raised _NotKnown for too little
    memory. From within _TURNS.together()."""
    try:
        return ask()
    except _common._NotKnown as e:
        if e.reason != "memory" or getattr(_ALONE, "now", False):
            raise
    with _TURNS.by_itself():
        _ALONE.now = True
        try:
            return ask()
        finally:
            _ALONE.now = False


def _ask_twice(jxl_path, line=None):
    """Does the JPEG in this JXL come back? As the look asks (_answer_of), for
    whoever acts on the answer:
      ("yes", md5)      it does, and is the one `line` (an MD5, or None) names;
      ("no", None)      asked twice, the second time from the disk, not from
                        Windows' memory, it did not;
      ("another", md5)  asked twice, the same other JPEG came than `line` names.
    _common._NotKnown for everything else: djxl did not run or did not end by
    itself, had too little memory (asked again alone), could not open the file, or
    gave two different answers; the file changed. **None of those is a no.**"""
    return _with_room(lambda: _two_questions(jxl_path, line))


def _two_questions(jxl_path, line):
    before, answers, missed = _stat_identity(jxl_path), [], False
    while len(answers) < 2:
        if missed:
            time.sleep(0.3)             # a virus scanner holds a new file for a moment
        if answers or missed:
            _read_from_disk_next(jxl_path)
        md5, why = _ask_for_jpeg(jxl_path)
        if md5 is None and why != "no":
            if answers or missed:
                raise _common._NotKnown(why)
            missed = True
            continue
        if md5 and not answers and (line is None or md5 == line
                                    or _line_is_the_jxls_own_md5(jxl_path, line)):
            return "yes", md5
        answers.append(md5)
    if answers[0] != answers[1]:
        raise _common._NotKnown("differs")
    if _stat_identity(jxl_path) != before:
        raise _common._NotKnown("changed")
    if _whole_md5(jxl_path) is None:    # its drive went, or somebody took it for themselves
        raise _common._NotKnown("open")
    return ("another", md5) if md5 else ("no", None)


def _until_two_agree(path):
    """The MD5 of the JPEG that two of at most three answers name, None when djxl said
    no twice and nothing else: what is written down is never one answer's word.
    _common._NotKnown as _ask_twice."""
    answers, missed = [], False
    while True:
        if missed and not answers:
            time.sleep(0.3)
        if answers or missed:
            _read_from_disk_next(path)
        md5, why = _ask_for_jpeg(path)
        if md5 is None and why != "no":
            if missed:
                raise _common._NotKnown(why)
            missed = True
            continue
        if md5 in answers and (md5 or not any(answers)):
            return md5
        answers.append(md5)
        if len(answers) == 3:
            raise _common._NotKnown("differs")


def _marks_of(jxl_path):
    """(src values, srcsum values) of the toolkit's own marks in a JXL, by ExifTool.
    _common._NotKnown when it gave no answer: that is not "none"."""
    try:
        r = _run_exiftool_argfile(["-j", "-s", "-s", "-XMP-dc:Relation", str(jxl_path)],
                                  timeout=EXIFTOOL_TIMEOUT)
        said = [e for e in json.loads(r.stdout or "[]") if isinstance(e, dict) and e.get("SourceFile")]
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        raise _common._NotKnown("tool", f"ExifTool gave no answer ({e})") from None
    srcs, srcsums = _read_all_source_marker_values(jxl_path) if said else ([], [])
    # (Nothing about it at all, or it answered once and then no more.)
    if not said or not (srcs or srcsums) and SRC_PREFIX in str(said[0].get("Relation")):
        raise _common._NotKnown("tool", "ExifTool gave no answer")
    return srcs, srcsums


def _marks_answer(jxl_path):
    """(state, reason, md5) of a JXL whose JPEG does not come back: can the
    toolkit's own marks be removed, and does it work then? On a copy in TEMP_DIR."""
    cut = _common._jxl_whole(jxl_path) is False         # (ExifTool cannot write into one)
    try:
        srcs, srcsums = _marks_of(jxl_path)
    except _common._NotKnown:
        return ("damaged", "cut", None) if cut else ("unread", "tool", None)
    if not (srcs or srcsums):
        return "broken", "no_marks", None
    if cut:
        return "damaged", "cut", None
    work = _common._new_folder_in(TEMP_DIR or tempfile.gettempdir(), "jxl_repair_")
    try:
        md5 = _copy_without_marks(jxl_path, work / f"{jxl_path.stem}.tmp", {
            "src": (srcs or [None])[-1], "srcsum": (srcsums or [None])[-1]})
        return ("mendable", "marks", md5) if md5 else ("broken", "still_fails", None)
    except _common._NotKnown as e:
        return "unread", "memory" if e.reason == "memory" else "tool", None
    except _common._LeftAlone as e:             # (a copy that is not whole says nothing about the file)
        return ("broken", "signed", None) if e.reason == "signed" else ("unread", "tool", None)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _whole_md5(path):
    """The MD5 of the file as it is on the disk now, None when it cannot be read."""
    try:
        return md5_of_file(path)
    except OSError:
        return None


def _lines_unread(jxl_path) -> bool:
    """Is there a checksums.md5 beside it that cannot be read? read_md5_db says
    "no line" then."""
    db = jxl_path.parent / CHECKSUMS_FILENAME
    try:
        with open(db, "r", encoding="utf-8-sig") as f:
            f.read()
    except FileNotFoundError:
        return False
    except (OSError, ValueError):
        return True
    return False


def _no_whole_jxl(jxl_path):
    """Is this no JXL any more, as far as its boxes go, up to the picture (the box
    with the JPEG's data stands before it)? None when it cannot be read."""
    try:
        with open(jxl_path, "rb") as f:
            head, end = f.read(12), f.seek(0, 2)
            if head[:2] == b"\xff\x0a":
                return False
            if head != _JXL_SIGNATURE:
                return True
            at = 12
            while at + 8 <= end:
                f.seek(at)
                h = f.read(16)
                size, kind = int.from_bytes(h[:4], "big"), h[4:8]
                if kind in (b"jxlc", b"jxlp"):
                    return False
                size = int.from_bytes(h[8:16], "big") if size == 1 else size
                if size < 8:
                    return True
                at += size
            return True
    except OSError:
        return None


def _answer_of(f, state, facts) -> dict:
    """What the line of this file says. state: the audit's own answer, counted as
    always; a "no" of it is asked anew here."""
    try:
        st = os.stat(f)
    except OSError:
        st = None
    d = {"size": st and st.st_size, "date": st and st.st_mtime_ns}
    if st and not os.access(f, os.W_OK):
        d["read_only"] = True

    def says(state, reason="", jpeg=None):
        if state not in ("unread", "none") and facts.get("stat") != (st and (st.st_size, st.st_mtime_ns)):
            state, reason, jpeg = "unread", "changed", None
        d.update(state=state, reason=reason)
        if jpeg:
            d["jpeg"] = jpeg
        if facts.get("irfanview") and state in ("same", "back"):
            d["irfanview"] = facts["irfanview"]
        if state in ("same", "back", "mendable", "another", "broken"):
            d.update(_order_tells(f, {"jpeg": jpeg}))
        return d
    if st is None:
        return says("unread", "gone")
    if state == "ok":
        if facts.get("line"):
            return says(*_by_its_line(f, facts["jpeg"]))
        return says("unread", "lines") if _lines_unread(f) else says("back", "no_line", facts.get("jpeg"))
    try:
        s, reason, jpeg = _second_answer(f, state, facts)
        if reason == "memory":
            with _TURNS.by_itself():
                _ALONE.now = True
                try:
                    s, reason, jpeg = _second_answer(f, state, facts)
                finally:
                    _ALONE.now = False
    except Exception:                   # noqa: BLE001 (nothing here may turn into a "no")
        s, reason, jpeg = "unread", "tool", None
    if s in ("broken", "another", "damaged", "differs"):
        if _whole_md5(f) is None:       # its drive went, or somebody took it for themselves
            s, reason, jpeg = "unread", "open", None
        elif not _tool_at_least("djxl", 0, 13) and s != "damaged":
            s, reason, jpeg = "unread", "old_djxl", None      # (#669: it cannot read what cjxl 0.13 wrote)
        try:
            st = os.stat(f)
        except OSError:
            return says("unread", "gone")
    return says(s, reason, jpeg)


def _second_answer(f, state, facts):
    """(state, reason, md5) of a file the audit said no such good thing of."""
    if state == "no_jbrd":              # the first bytes tell: a folder of masters is not read whole
        broken = _no_whole_jxl(f)
        if not broken:
            return ("none", "", None) if broken is False else ("unread", "open", None)
    elif state == "unread" and os.path.isdir(f.parent):
        time.sleep(0.3)                 # a virus scanner holds a new file for a moment
    if _whole_md5(f) is None:
        return "unread", "open", None
    _read_from_disk_next(f)
    box, line = _jbrd_box_state(f), read_md5_db(f)
    if box is None:
        return "unread", "open", None
    line = line and line.lower()
    if line and (not re.fullmatch(r"[0-9a-f]{32}", line) or _line_is_the_jxls_own_md5(f, line)):
        line = None
    if not box:
        broken = _no_whole_jxl(f)
        if state not in ("no_jbrd", "unread") or broken is None:
            return "unread", "changed", None    # the audit has seen a JPEG in it
        if not broken:
            return "none", "", None
        if _lines_unread(f):
            return "unread", "lines", None
        return ("broken", "no_jxl", None) if line else ("damaged", "no_jxl", None)
    if state == "no_jbrd":              # there is one after all: whoever wrote it did so just now
        return "unread", "changed", None
    if facts.get("differs"):            # the audit asked twice already
        return "differs", "no_yes", None
    first = facts.get("jpeg")           # the JPEG the first question brought
    asked = bool(first) or facts.get("why") == "no"     # was the first question answered at all?
    md5, why = _ask_for_jpeg(f)
    if md5 is None and why == "no" and not asked:
        asked = True
        _read_from_disk_next(f)
        md5, why = _ask_for_jpeg(f)
        if md5:
            return "differs", "no_yes", md5
    if md5 is None and why != "no":
        return "unread", why, None
    if asked and bool(md5) != bool(first):
        return "differs", "no_yes", md5 or first
    if md5 is None:
        return _marks_answer(f)
    if first and md5 != first:
        return "differs", "two_jpegs", None
    if line is None:
        return ("unread", "lines", None) if _lines_unread(f) else ("back", "no_line", md5)
    return _by_its_line(f, md5) if md5 == line else ("another", "line", md5)


def _by_its_line(f, md5):
    """(state, reason, md5) of an archive that gives back the JPEG its line names. After
    its marks were taken out that need not be the one it was made from."""
    before = _jpeg_before(f)
    if before is None or before == md5:
        return "same", "", md5
    return "back", "no_line" if before == _NOBODY_KNOWS else "mended", md5


def cmd_repair_jbrd(args) -> int:
    """Audit (and fix) JXLs whose jbrd reconstruction is broken.

    v2.0.0-v2.0.3 wrote XMP provenance markers into jbrd containers; for any
    source JPEG that already had XMP that makes djxl --reconstruct_jpeg fail,
    so the original JPEG is no longer recoverable bit-exactly even though the
    image data is intact. For every JXL under the input root:

      * no jbrd box          -> not applicable (nothing to reconstruct)
      * cannot be read       -> COULD NOT BE READ, an error (rc7: never "no jbrd")
      * reconstruction OK    -> fine, left untouched — with a checksums.md5
                                line, only when the rebuilt JPEG is the one the
                                line names (REBUILDS ANOTHER JPEG otherwise, an
                                error, nothing changed: rc7, #738)
      * nobody could tell    -> NOT KNOWN, an error, nothing written: djxl gave
                                no answer (no memory for it, ended from outside),
                                or two different ones (_ask_twice)
      * reconstruction fails -> asked twice; the markers are stripped ON A COPY and the
                                reconstruction retested; only a copy that
                                reconstructs replaces the file (REPAIRED),
                                otherwise the file is left as it was
                                (STILL BROKEN)

    A repaired file rebuilds a JPEG with IDENTICAL image data; its metadata
    bytes differ from the original (exiftool re-serializes the XMP packet),
    so its MD5 is not the original's. With --dry-run nothing is written.

    Every jbrd JXL that reconstructs (or was just repaired) is also checked
    for the EXIF layout IrfanView needs (#562, _exif_place): a
    Brotli-compressed Exif box (the cjxl default before v2.19.2), or one too
    far behind in the file, is rewritten by _relayout_one_jbrd — codestream and jbrd
    untouched, the very same JPEG rebuilt, or the file is left as it was.
    Exit code: 1 when any file is STILL BROKEN, REBUILDS ANOTHER JPEG, NOT KNOWN or
    COULD NOT BE READ; 0 otherwise (a layout that could not be fixed is a
    warning: the archive itself is fine).
    """
    log_file = setup_logger()
    _mend_cut_exports(args, False, args.dry_run)
    root = args.input
    _files, _unread, _leftovers = _common._every_jxl(root)
    if getattr(args, "answer", None):       # for a program: the walk of both scripts
        files = _files
    else:
        _sieve = _common._AsideSieve()
        files = [root] if root.is_file() else sorted(
            f for f in root.rglob("*.jxl") if not _sieve.passes_over(f.parent))
        _sieve.say(_G)
    found, files = files, [f for f in files if f.is_file()]
    logger.info(f"Repair: auditing {len(files)} JXL file(s) under {root}"
                + (" (dry run: nothing is written)" if args.dry_run else ""))
    _common._say_leftovers(_G, _leftovers)
    if not args.dry_run:
        _sweep_orphan_temps(files)
    counts = {"ok": 0, "repaired": 0, "broken": 0, "no_jbrd": 0, "unknown": 0,
              "unread": 0, "mismatch": 0, "relaid": 0, "relay_failed": 0, "cloud": 0}
    lock = threading.Lock()
    t0 = time.time()
    # The EXIF layout step (#562) needs cjxl; the reconstruction repair does
    # not, and must still run on a machine without it.
    answer = _Answer(getattr(args, "answer", None), root)
    relayout = not COMPRESS_METADATA_BOXES and shutil.which("cjxl") is not None
    if not COMPRESS_METADATA_BOXES and not relayout:
        logger.warning("cjxl not found: the EXIF layout for IrfanView is not checked "
                       "in this run (the JPEG recovery is)")

    def work(f, facts):
        lines = []          # (level, text), logged together under the lock
        facts["stat"] = _stat_identity(f) if answer else None
        _jb = _jbrd_box_state(f)
        if not _jb:
            if _jb is None:
                # T1b (rc7): a file that cannot be read is "cannot tell" —
                # never "without jbrd (not applicable)" (#563's rule).
                lines.append((logger.error, "COULD NOT BE READ (locked by another "
                                            "program, or gone?) — whether it is a JPEG "
                                            "archive cannot be told; run the audit again"))
                return "unread", False, lines
            return "no_jbrd", False, lines
        state = "ok"
        # T1b (rc7): "OK" is a checked answer where the archive has its
        # checksums.md5 line — the JPEG rebuilt now must be the one the line
        # names. djxl 0.11/0.12 rebuild ANOTHER JPEG, with exit 0, from an
        # archive cjxl 0.13 wrote with its defaults (#669).
        stored = read_md5_db(f)
        self_hash, before = None, None

        def ask():
            """_ask_twice, or None when that could not be told: said then."""
            try:
                said, md5 = _ask_twice(f, stored and stored.lower())
            except _common._NotKnown as e:
                facts["differs"] = e.reason == "differs"
                lines.append((logger.error, (f"NOT KNOWN whether its JPEG comes back ({e}) — "
                                             f"nothing was written; run --repair-jbrd again")))
                return None
            facts.update(jpeg=md5, why="" if md5 else "no")
            return said
        if stored is None:
            said = ask()
        else:
            # rc8 (Fable's S4): a self-hash line naming other bytes (the
            # file rewritten, its new line never filed) made the archive
            # "swapped" for every gate. Hashed before the reconstruction and
            # after it, re-filed below only for bytes that rebuilt the JPEG.
            self_hash = read_jxl_self_hash_db(f)
            if self_hash is not None:
                try:
                    before = md5_of_file(f)
                except OSError:
                    before = None
            said = ask()
            if said == "yes" and facts["jpeg"] != stored.lower():
                # A-056: another program's checksums.md5 (md5sum *): judged
                # as an archive without a line — it rebuilds, nothing more.
                stored, self_hash, before = None, None, None
            facts["line"] = stored is not None
            if said == "another":
                hint = ("this djxl is older than 0.13, and an archive cjxl 0.13 wrote with "
                        "its defaults rebuilds another JPEG with it (#669, "
                        "docs/known_issues.md): check it with djxl 0.13 or later"
                        if not _tool_at_least("djxl", 0, 13) else
                        "the JXL is not the file that line was written for, or it is "
                        "damaged: keep the original JPEG if you still have it")
                lines.append((logger.error, f"REBUILDS ANOTHER JPEG (not the one its "
                                            f"checksums.md5 line names — {hint})"))
                return "mismatch", False, lines
            if said == "yes" and before is not None and before != self_hash:
                try:
                    _same = md5_of_file(f) == before
                except OSError:
                    _same = False
                if not _same:
                    pass        # changed meanwhile: left for the next audit
                elif args.dry_run:
                    lines.append((logger.warning,
                                  "WOULD RE-FILE ITS SELF-HASH LINE (the line names other "
                                  "bytes; this file rebuilds the JPEG its checksums.md5 "
                                  "line names)"))
                elif store_jxl_self_hash_db(f, before) is False:
                    lines.append((logger.warning,
                                  "SELF-HASH LINE NOT RE-FILED (checksums.md5 held by "
                                  "another program?) — run --repair-jbrd again"))
                else:
                    lines.append((logger.warning,
                                  "SELF-HASH LINE RE-FILED (it named other bytes; this file "
                                  "rebuilds the JPEG its checksums.md5 line names)"))
        if said is None:
            return "unknown", False, lines
        note = {}
        if said == "no":
            try:
                state, detail = _repair_one_jbrd(f, args.dry_run, note=note)
            except Exception as e:
                # Nothing of one file may abort the whole audit, and what ended
                # this question is no word about the file.
                state, detail = "unknown", f"repair raised {type(e).__name__}: {e}"
            if state == "repaired":
                lines.append((logger.warning, (
                    f"REPAIRED (the very JPEG its line names is recoverable again -- {detail})"
                    if note.get("original") else
                    f"REPAIRED (JPEG recoverable again with identical image "
                    f"data; its metadata bytes "
                    f"{'can differ' if note.get('original') is None else 'differ'} from the "
                    f"original -- {detail})")))
            elif state == "repairable":
                state = "repaired"
                lines.append((logger.warning, f"WOULD REPAIR ({detail})"))
            elif state == "unknown" or _old_djxl_says(note):
                # Its JPEG does not come back; whether the marks are why is not known.
                _why = detail if state == "unknown" else _common._NotKnown("old_djxl")
                lines.append((logger.error, (f"NOT KNOWN whether its JPEG can come back ({_why}) — "
                                             f"nothing was written; run --repair-jbrd again")))
                return "unknown", False, lines
            else:
                lines.append((logger.error, f"STILL BROKEN ({detail})"))
                return "broken", False, lines
        # IrfanView: plain Exif before the XMP and the image data (#562). A
        # file this run just repaired is checked on disk; in a dry run the
        # unrepaired original is what gets looked at.
        # COMPRESS_METADATA_BOXES: the user chose size over IrfanView.
        relaid = False
        problem = _irfanview_layout_problem(f) if relayout else None
        if problem and not (args.dry_run and state == "repaired"):
            try:
                rstate, rdetail = _relayout_one_jbrd(
                    f, args.dry_run, problem, note.get("stat"),
                    jpeg=facts.get("jpeg") if state == "ok" else note.get("md5"))
            except Exception as e:
                rstate, rdetail = "failed", f"{problem}: {type(e).__name__}: {e}"
            if rstate in ("failed", "unknown"):
                lines.append((logger.warning, f"EXIF LAYOUT LEFT AS IS ({rdetail})"))
                relaid = None
                facts["irfanview"] = "stays" if rstate == "failed" else "unknown"
            else:
                relaid = True
                facts["irfanview"] = "fix"
                lines.append((logger.info,
                              ("WOULD MAKE EXIF READABLE" if args.dry_run
                               else "EXIF MADE READABLE") + f" ({rdetail})"))
        if state == "ok" and not lines:
            lines.append((logger.info, "OK"))
        return state, relaid, lines

    def run_one(f):
        if not answer:
            with _TURNS.together():
                return look_at(f)
        st = _only_in_cloud(f)
        if st:
            with lock:
                counts["cloud"] += 1
            return answer.line(path=os.path.abspath(f), size=st.st_size, date=st.st_mtime_ns, state="cloud", reason="")
        with _TURNS.together():
            return look_at(f)

    def look_at(f):
        facts = {}
        try:
            state, relaid, lines = work(f, facts)
        except Exception as e:
            state, relaid, lines = "unknown", False, [
                (logger.error, (f"NOT KNOWN (audit raised {type(e).__name__}: {e}) — run "
                                f"--repair-jbrd again"))]
        with lock:
            counts[state] += 1
            if relaid:
                counts["relaid"] += 1
            elif relaid is None:
                counts["relay_failed"] += 1
            done = sum(counts[k] for k in ("ok", "repaired", "broken", "no_jbrd", "unknown",
                                           "unread", "mismatch", "cloud"))
            left = (time.time() - t0) / done * (len(files) - done)
            eta = f"  ~{left / 60:.0f} min left" if done % 25 == 0 and left > 60 else ""
            for log, text in lines:
                log(f" [{done}/{len(files)}] {text} | {f.name}{eta}")
            if not lines and eta:
                logger.info(f" [{done}/{len(files)}]{eta}")
        if answer:
            answer.file(f, "unread" if state == "unknown" else state, facts)

    if answer:
        # Listed, and gone before it was its turn: that is no "nothing there".
        _here = set(files)
        _lost = [f for f in found if f not in _here and not f.is_dir()]
        answer.begin(files + _lost, _unread, _leftovers)
        for f in _lost:
            answer.line(path=os.path.abspath(f), size=None, date=None, state="unread", reason="gone")

    with ThreadPoolExecutor(max_workers=max(1, min(getattr(args, "workers", 1) or 1, 8))) as pool:
        _futs = [pool.submit(run_one, f) for f in files]
        try:
            for _f in _as_completed(_futs):
                _f.result()
        except _AnswerLost as e:
            pool.shutdown(wait=False, cancel_futures=True)
            logger.error(f"--answer: the file cannot be written ({e}) - stopped")
            return 2
        except BaseException:
            # What list(pool.map(...)) did when it was left: the queued files
            # are not started (a Ctrl+C here stops the mode; the pool's exit
            # waited for every one of them).
            pool.shutdown(wait=False, cancel_futures=True)
            raise
    ok, repaired = counts["ok"], counts["repaired"]
    still_broken, no_jbrd = counts["broken"], counts["no_jbrd"]
    unread, mismatch, unknown = counts["unread"], counts["mismatch"], counts["unknown"]
    logger.info(f"Repair summary: {ok} OK, {repaired} "
                + ("repairable (dry run)" if args.dry_run else "repaired")
                + f", {still_broken} still broken, {no_jbrd} without jbrd"
                + (f", {mismatch} rebuild another JPEG than their checksums.md5 line"
                   if mismatch else "")
                + (f", {unread} could not be read" if unread else "")
                + (f", {unknown} not known (no answer, or two different ones)" if unknown else "")
                + (f", {counts['cloud']} wait in the cloud and were not looked at" if counts["cloud"] else ""))
    if counts["relaid"] or counts["relay_failed"]:
        logger.info(f"EXIF for IrfanView: {counts['relaid']} file(s) "
                    + ("would be fixed (dry run)" if args.dry_run else "fixed")
                    + (f", {counts['relay_failed']} left as they were (see the warnings)"
                       if counts["relay_failed"] else ""))
    if still_broken:
        logger.error("These files can no longer reproduce their original "
                     "JPEG -- keep any source JPEGs you still have.")
    # Emit the machine-readable summary from INSIDE the repair path: main()
    # routes the repair with sys.exit(cmd_repair_jbrd(...)) before its own
    # emit_summary_json, so --summary-json used to print nothing at all for a
    # repair run (and the wrapper labelled it "[no summary]").
    _extras = {"without jbrd (not applicable)": no_jbrd}
    if args.dry_run:
        _extras["repairable (dry run)"] = repaired
    if counts["relaid"]:
        _extras["EXIF made readable by IrfanView"
                + (" (dry run)" if args.dry_run else "")] = counts["relaid"]
    if counts["relay_failed"]:
        _extras["EXIF layout left as is"] = counts["relay_failed"]
    if mismatch:
        _extras["rebuild another JPEG than their checksums.md5 line"] = mismatch
    if unread:
        _extras["could not be read"] = unread
    if unknown:
        _extras["not known whether the JPEG comes back"] = unknown
    record_summary(ok=ok + repaired, overwritten=0, skipped=no_jbrd,
                   errors=still_broken + mismatch + unread + unknown, log_file=log_file,
                   extras=_extras, dry_run=bool(args.dry_run))
    emit_summary_json(args.summary_json)
    _exit = 1 if (still_broken or mismatch or unread or unknown) else 0
    if answer:
        answer.line(over=True, exit=_exit)
        answer.close()
    return _exit


def _old_djxl_says(note) -> bool:
    """Is this "no" the word of a djxl from before 0.13 alone (#669)?"""
    return note.get("reason") == "broken" and not _tool_at_least("djxl", 0, 13)


def _order_one(row, did):
    """The packed JPEG `row` of --only LIST: (state, reason, words), `did` gets the
    mends (_common._order_run; the table: above ORDER_LIST_KIND). Never more than
    row.may allows: marks go out only with "jpeg". Where the JPEG comes back with them
    in, "camera" alone moves the EXIF and the marks stay."""
    f = row.path
    box = _jbrd_box_state(f)
    if box is None:
        return "left", "open", "it cannot be read (open in another program?)"
    if not box:
        return "elsewhere", "not_packed", ""
    expect = (row.size, row.date)
    if _stat_identity(f) != expect:
        return "left", "changed", "its size or date is not the one of the look"
    if not row.may & {"jpeg", "camera"}:
        return "left", "packed", "a packed JPEG gets no small picture"
    with _TURNS.together():
        if _lines_unread(f):
            return "left", "lines", "its checksums.md5 cannot be read"
        line = (read_md5_db(f) or "").lower()
        said, jpeg = _ask_twice(f, line if re.fullmatch(r"[0-9a-f]{32}", line) else None)
        if said == "another":
            if not _tool_at_least("djxl", 0, 13):
                raise _common._NotKnown("old_djxl")
            return "left", "another", "it gives another JPEG back than its checksums.md5 line names"
        note = {}
        if said == "no":
            if _common._jxl_whole(f) is False:
                return "left", "damaged", _DAMAGED
            if "jpeg" not in row.may:
                marks = _common._own_marks_in_boxes(f)
                if marks or marks is None and any(_marks_of(f)):
                    return "left", "marks", ("its JPEG does not come back, it has jxl-photo's old "
                                             "marks, and only its camera data was allowed")
                if not _tool_at_least("djxl", 0, 13):
                    raise _common._NotKnown("old_djxl")
                return "left", "broken", "its JPEG does not come back, and it has none of our marks"
            state, words = _repair_one_jbrd(f, False, expect, note)
            if _old_djxl_says(note):
                raise _common._NotKnown("old_djxl")
            if state != "repaired":
                return ("unknown" if state == "unknown" else "left"), note["reason"], words
            did.append("jpeg")
            jpeg, expect = note["md5"], note["stat"]
        more = {"jpeg": jpeg}
        if "jpeg" in did:
            more["original"] = note["original"]
        if "camera" not in row.may:
            return "right", "", "", more
        return *_camera_of(f, expect, note, jpeg, did), more


def _camera_of(f, expect, note, jpeg, did):
    """(state, reason, words) of the camera data of a packed JPEG that comes back."""
    place, why = _common._exif_place(f)
    if place == "shown":
        return "right", "", ""
    if place in ("none", "several"):
        return "left", {"none": "no_exif"}.get(place, place), why
    if place == "unread":
        return "left", ("exif" if why == _common._EXIF_PLACE_WORDS["unread"] else "open"), why
    if COMPRESS_METADATA_BOXES:
        return "left", "setting", "COMPRESS_METADATA_BOXES asks for a compressed EXIF"
    if shutil.which("cjxl") is None:
        return "left", "no_tool", "cjxl is not here"
    state, words = _relayout_one_jbrd(f, False, why, expect, note, jpeg)
    if state != "relaid":
        return ("unknown" if state == "unknown" else "left"), note["reason"], words
    did.append("camera")
    return "done", "", ""


def _order_tells(f, known) -> dict:
    """"marks" and "jpeg_beside" of a packed JPEG (above ORDER_LIST_KIND). `known`: the
    MD5 of the JPEG that comes back, as "jpeg", or not."""
    jpeg = known.get("jpeg")                # (then the JXL itself is not read once more)
    sums = {_jpeg_named(f)} if not jpeg else {jpeg, _jpeg_before(f), read_md5_db(f)}
    sums -= {None, _NOBODY_KNOWS}
    beside = _common._jpegs_beside(f)
    there = False
    for p in beside:
        md5 = p and sums and _whole_md5(p)
        if md5 in sums:
            there = True
            break
        if not md5:
            there = None
    return {"marks": _common._own_marks_in_boxes(f), "jpeg_beside": there}


def cmd_order(args) -> int:
    """--repair-jbrd --only LIST --answer OUT: args.only holds the rows."""
    setup_logger()
    return _common._order_run(_G, args, args.only, _order_one,
                              min(getattr(args, "workers", 1) or 1, 8), tell=_order_tells)


@_holds_staging
def process_group_transcode(group_pairs: list, workers: int, decode: bool,
                            verify: bool, mode: int, reconvert_val: bool, smart: bool,
                            effort: Optional[int] = None) -> list:
    """Transcode every pair in parallel.

    Called ONCE with every planned pair. It used to be called once per output
    FOLDER, which throttled the run: a folder with fewer files than `workers`
    could never fill the pool and every folder boundary drained it. The staging
    move stays per-folder and still runs in bulk — it fires when that folder's
    last file lands, so staging holds only the folders still in flight.

    `effort` None = CJXL_EFFORT, read at the call (A-156: the default was a
    literal 7, which a caller leaving it out would have run with).
    """
    if effort is None:
        effort = CJXL_EFFORT
    use_staging = TEMP2_DIR is not None
    staging_dir = Path(TEMP2_DIR) if use_staging else None
    if use_staging:
        staging_dir.mkdir(parents=True, exist_ok=True)

    _auto_repaired.clear()

    ext = ".jpg" if decode else ".jxl"
    tasks = []
    for src, final_out in group_pairs:
        write_out = (staging_dir / f"{uuid.uuid4().hex}_{src.stem}{ext}") if use_staging else final_out
        tasks.append((src, write_out, final_out))

    moved_finals = set()
    refused_moves = {}      # str(src) -> why (#615)
    failed_moves = set()    # str(src) (#624)
    missing_staged = {}     # str(src) -> "absent"/"unreadable" (U-27)

    def _move_dest_from_staging(dest_tasks, status_map):
        """Bulk-move one destination folder's outputs out of staging."""
        moved = 0
        for src, write_out, final_out in dest_tasks:
            status = status_map.get(str(src), "error")
            if status == "same":                # nothing to move: it is there already
                moved_finals.add(os.path.normcase(str(final_out)))
                continue
            if status not in ("ok", "reconvert"):
                # "aborted" is as silent as "skipped": nothing was written,
                # and one line per never-attempted file is the wall of noise
                # the abort exists to prevent.
                if status not in ("skipped", "aborted"):
                    if _path_state(write_out) != _PATH_ABSENT:
                        logger.warning(f"  KEEP in staging ({status}) | {write_out.name}")
                    # else: the worker already deleted the bad output itself
                    # (e.g. md5_fail) — logging KEEP for a file that no longer
                    # exists sends the user hunting for nothing.
                continue
            _staged = _path_state(write_out)
            if _staged != _PATH_PRESENT:
                # Round 122 (U-27): an ERROR, never a quiet KEEP counted as
                # success -- nothing reached the folder.
                missing_staged[str(src)] = _staged
                logger.error(f"  STAGING FILE MISSING, nothing moved | {write_out.name} -> "
                             f"{final_out} | the staged file is {_staged}")
                continue
            # A locked/readonly destination must not abort the whole batch:
            # the file stays in staging and is logged for manual recovery.
            _why = (_output_changed_since_planned(final_out)
                    or (_path_state(final_out) != _PATH_ABSENT
                        and _source_changed_since_planned(src)))       # A-017
            if _why:
                refused_moves[str(src)] = _why
                logger.error(f"  REFUSED, kept in staging | {write_out.name} -> "
                             f"{final_out} | {_why}")
                continue
            # The last question before the new file takes the name, asked when
            # its bytes lie beside it: an older archive leaves only now.
            if _promote_from_staging(write_out, final_out, lambda p: (
                    _output_changed_since_planned(p) or _set_old_archive_aside(p))):
                _new_export_landed(final_out)
                moved += 1
                moved_finals.add(os.path.normcase(str(final_out)))
                if not decode:
                    _file_checksums(final_out, result_by_src.get(str(src)))
            else:
                _old_archive_back(final_out)
                failed_moves.add(str(src))
        if moved:
            logger.info(f" -> Moved {moved} file(s) from staging to {dest_tasks[0][2].parent}")

    # The destination checksum lines of an output, filed right after its move
    # (#556). They used to be written once the WHOLE run was over: a run
    # stopped in between (killed, Ctrl+C, a power cut) left every folder
    # already moved without them, and later deleting runs refused those JXLs.
    filed = set()
    result_by_src = {}

    def _file_checksums(final_out, r):
        if r is None or r[1] not in ("ok", "reconvert") or len(r) < 4 or not r[3]:
            return
        if _file_checksum_lines(final_out, r[3], r[4] if len(r) > 4 else None):
            filed.add(os.path.normcase(str(final_out)))

    # Per-destination bookkeeping so a folder can be flushed the moment its last
    # file lands, instead of stalling the pool at every folder boundary.
    tasks_by_dest = {}
    pending_by_dest = {}
    for task in tasks:
        dest = task[2].parent
        tasks_by_dest.setdefault(dest, []).append(task)
        pending_by_dest[dest] = pending_by_dest.get(dest, 0) + 1

    results = []
    status_map = {}
    for _s, _w, _f in tasks:
        _record_source_identity(_s)      # X2: before anything reads it
    if not decode:
        _say_unfinished_new_exports(group_pairs)
    with contextlib.ExitStack() as _at_end, ThreadPoolExecutor(max_workers=workers) as ex:
        _at_end.callback(_close_aside_run)
        if decode:
            futures = {ex.submit(decode_one_transcode, s, w, f, verify, reconvert_val, smart): (s, w, f)
                      for s, w, f in tasks}
        else:
            futures = {ex.submit(encode_one_transcode, s, w, f, reconvert_val, effort, smart): (s, w, f)
                       for s, w, f in tasks}
        for fut in _as_completed(futures):
            task = futures[fut]
            try:
                result = fut.result()
            except Exception as e:
                # An exception escaped the worker entirely — one bad file must
                # not kill the whole batch.
                n, total = next_count()
                logger.error(f"[{n}/{total}] ERROR | {task[0].name} | {e}")
                result = (str(task[0]), "error", str(e), None)
            results.append(result)
            status_map[result[0]] = result[1]
            result_by_src[result[0]] = result

            # Flush this destination folder once every one of its files is done.
            # Runs on the main thread (inside the as_completed loop), so no two
            # moves ever race for the same file.
            dest = task[2].parent
            pending_by_dest[dest] -= 1
            if use_staging and pending_by_dest[dest] == 0:
                _move_dest_from_staging(tasks_by_dest[dest], status_map)

    if use_staging:
        if not decode:  # Only for encode (decode doesn't create checksums in staging)
            # Distribute each checksum to the folder its own output landed in,
            # keyed by the TASK.
            #
            # This used to parse the staging checksums.md5 back and match its
            # lines by output FILENAME. Two sources with the same basename —
            # a/photo.jpg and b/photo.jpg, both becoming photo.jxl in different
            # destination folders — collapsed to one key: both lines were filed
            # under one folder and the other got none. Worse, the "unmatched"
            # fallback appended lines to the first successful task's folder,
            # writing a hash for a file that is not there. A later decode of
            # that folder verifies against a foreign hash and reports MD5-FAIL
            # on a perfectly good file.
            #
            # The md5 is already in each result (index 3), so nothing needs to
            # be parsed back at all.
            _stranded = 0
            for _r in results:
                if _r[1] not in ("ok", "reconvert") or len(_r) < 4 or not _r[3]:
                    continue
                _final = Path(_r[2])
                # Only for outputs that actually reached their destination: a
                # checksum must never claim coverage of a file still in staging.
                if os.path.normcase(str(_final)) not in moved_finals:
                    _stranded += 1
                    continue
                if os.path.normcase(str(_final)) in filed:
                    continue                    # filed at its move (#556)
                # Its filing at the move failed: one more try. The JXL's own
                # md5 rode out of the worker at result[4] and goes next to the
                # source hash (the staging copy dies with the staging db).
                _file_checksum_lines(_final, _r[3], _r[4] if len(_r) > 4 else None)
            staging_db = staging_dir / CHECKSUMS_FILENAME
            if _path_state(staging_db) == _PATH_PRESENT:
                if _stranded:
                    # Something did not leave staging (a failed move). Its md5
                    # was deliberately NOT filed at the destination — but
                    # deleting the staging db too threw the only copy of that
                    # hash away, so a file recovered from staging by hand had
                    # lost its provenance for good.
                    logger.warning(
                        f"  Keeping {staging_db}: {_stranded} output(s) did not leave "
                        f"staging cleanly and their checksums live only there. Before "
                        f"the next run, put each line in its destination's "
                        f"checksums.md5 — and the file, where MOVE FAILED above says "
                        f"the folder does not hold it: a new run starts with an empty "
                        f"staging checksums.md5.")
                else:
                    try:
                        staging_db.unlink()
                    except OSError:
                        pass

    if refused_moves:
        results = [(r[0], "error",
                    f"REFUSED to write {Path(r[2]).name}: {refused_moves[r[0]]} — "
                    f"its output is kept in staging and the source is kept", None)
                   if r[0] in refused_moves else r for r in results]
    if failed_moves:
        # #624: an output that did not reach its folder is an error, not "ok".
        results = [(r[0], "error",
                    f"MOVE FAILED: {Path(r[2]).name} did not reach its folder cleanly "
                    f"(MOVE FAILED above says what the folder holds now) — the source "
                    f"is kept", None)
                   if r[0] in failed_moves else r for r in results]
    if missing_staged:
        # Round 122 (U-27): counted as an error like a failed move.
        results = [(r[0], "error",
                    f"STAGING FILE MISSING: the staged {Path(r[2]).name} was "
                    f"{missing_staged[r[0]]} when its folder left staging -- nothing "
                    f"reached the folder and the source is kept", None)
                   if r[0] in missing_staged else r for r in results]

    # Any mode, not just 8: the mode decides where the output lands, deleting
    # the source is a separate opt-in. Every gate below certifies THIS run's
    # output at its FINAL path, which is mode-independent.
    if DELETE_SOURCE:
        _delete_transcoded_sources(results, tasks, moved_finals, use_staging, decode)

    # For every count: up to date. (The gate above judged it as what this run made
    # and compared, no more and no less: result[3], the checksum line.)
    return [(r[0], "skipped", *r[2:]) if r[1] == "same" else r for r in results]


def _delete_transcoded_sources(results, tasks, moved_finals, use_staging, decode):
    """The delete gate of process_group_transcode, moved here unchanged (refactor plan 261113, A2)."""
    # Round 127: the original an earlier run sent for a source that now has
    # a perfect output goes BEFORE this gate may delete that source (only
    # while the source is there with the same bytes, _drop_redundant_copies).
    _drop_redundant_copies({r[0] for r in results if r[1] in ("ok", "reconvert", "same")})
    deleted = 0
    deleted_skipped = 0
    src_map = {str(s): (s, f) for s, _, f in tasks}
    for result in results:
        status = result[1]
        src_md5 = result[3] if len(result) > 3 else None
        # A skip is admitted only with DELETE_SKIPPED, and only so the
        # checks below can judge it on the FILE — never on the timestamp
        # that produced the skip.
        was_skipped = status == "skipped"
        if status not in ("ok", "reconvert", "same") and not (DELETE_SKIPPED and was_skipped):
            continue
        if _interrupted():
            # #702 (review S2): no source is deleted after a Ctrl+C.
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (interrupted with Ctrl+C) | {Path(result[0]).name}")
            _note_kept_line(result[0], f" KEEP (interrupted with Ctrl+C) | {Path(result[0]).name}")
            continue
        src_path, final_file = src_map.get(result[0], (None, None))
        if src_path is None or _path_state(final_file) != _PATH_PRESENT:
            # Every other refusal in this gate logs KEEP(reason) and counts;
            # a bare continue made an unverifiable output vanish from the
            # report entirely — a silent bypass of the fail-closed rule.
            _delete_stats["kept"] += 1
            logger.warning(
                f" KEEP (final output missing) | "
                f"{src_path.name if src_path is not None else result[0]}")
            _note_kept_line(result[0], f" KEEP (final output missing) | "
                f"{src_path.name if src_path is not None else result[0]}")
            continue
        _src_state = _path_state(src_path)
        if _src_state == _PATH_UNREADABLE:
            # Round 122 (U-31): a source that cannot be looked at is not gone.
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (the source cannot be looked at) | {src_path.name}")
            _note_kept_line(result[0], f" KEEP (the source cannot be looked at) | {src_path.name}")
            continue
        if _src_state == _PATH_ABSENT:
            # #619: nothing left to delete. Said as such — it used to
            # reach the reconstruction check and blame the jbrd box.
            logger.warning(f" {_SOURCE_GONE} | {src_path.name}")
            continue
        # A staged output whose move FAILED leaves a stale pre-existing
        # file at the final path: it passes exists()+integrity below, but
        # it is not the file this run wrote and verified. Fail closed.
        #
        # A SKIPPED file is the one legitimate exception: nothing was
        # written, so nothing was staged, so it can never be in
        # moved_finals. Without this the flag would look like it worked and
        # silently delete nothing whenever staging is configured.
        if (use_staging and not was_skipped
                and os.path.normcase(str(final_file)) not in moved_finals):
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (output never left staging) | {src_path.name}")
            _note_kept_line(result[0], f" KEEP (output never left staging) | {src_path.name}")
            continue
        if was_skipped:
            # This run wrote nothing, so there is no src_md5 from it — but
            # checksums.md5 can PROVE provenance, which is stronger than
            # anything the encoder's pixel comparison offers: it holds the
            # SOURCE's md5 keyed by the OUTPUT's name.
            #   encode (JPEG -> JXL): hash the source JPEG, compare.
            #   decode (JXL -> JPEG): the stored md5 IS the original JPEG's,
            #     so compare it against the recovered JPEG on disk.
            stored = read_md5_db(final_file if not decode else src_path)
            _actual = None
            if stored is not None:
                # A-056: a line that does not match and is the MD5 of the
                # .jxl itself is another program's (md5sum *): no line.
                try:
                    _actual = md5_of_file(src_path if not decode else final_file)
                except OSError:
                    _actual = None
                if (_actual is not None and _actual != stored
                        and _line_is_the_jxls_own_md5(src_path if decode else final_file,
                                                      stored)):
                    stored = None
            if (stored is None and not decode and not _ASIDE
                    and _adopt_reconstructed_archive(src_path, final_file)):
                stored = read_md5_db(final_file)      # #556
            if stored is None:
                # A run that sets originals aside writes no line, and needs
                # none: the reconstruction below is the proof, byte for byte.
                if DELETE_SOURCE_REQUIRE_MD5 and not _ASIDE:
                    _delete_stats["kept"] += 1
                    logger.warning(
                        f" KEEP (already archived, but no checksum to prove it came "
                        f"from this file) | {src_path.name}")
                    _note_kept_line(result[0], f" KEEP (already archived, but no checksum to prove it came "
                        f"from this file) | {src_path.name}")
                    continue
                if decode:
                    # #581, then T1 (rc7): without its checksum line nothing
                    # proves the JPEG on disk is the original — not even the
                    # reconstruction: djxl 0.11/0.12 rebuild another JPEG
                    # from some archives with exit 0, and a JPEG an earlier
                    # such rebuild left here matches it. The JXL is kept.
                    _delete_stats["kept"] += 1
                    logger.warning(
                        f" KEEP (already recovered, but no checksums.md5 line proves "
                        f"the JPEG here is the original) | {src_path.name}")
                    _note_kept_line(result[0], f" KEEP (already recovered, but no checksums.md5 line proves "
                        f"the JPEG here is the original) | {src_path.name}")
                    continue
                elif not _ASIDE:
                    logger.warning(
                        f" no checksum stored for this archived source: the "
                        f"reconstruction check below decides whether it goes "
                        f"| {src_path.name}")
            else:
                try:
                    actual = (_actual if _actual is not None
                              else md5_of_file(src_path if not decode else final_file))
                except OSError as e:
                    _delete_stats["kept"] += 1
                    logger.warning(
                        f" KEEP (checksum could not be verified: {e}) | "
                        f"{src_path.name}")
                    _note_kept_line(result[0], f" KEEP (checksum could not be verified: {e}) | "
                        f"{src_path.name}")
                    continue
                if actual != stored:
                    _delete_stats["kept"] += 1
                    logger.warning(
                        f" KEEP (already-archived output does NOT match this source: "
                        f"checksum mismatch) | {src_path.name}")
                    _note_kept_line(result[0], f" KEEP (already-archived output does NOT match this source: "
                        f"checksum mismatch) | {src_path.name}")
                    continue
                if decode and not _jxl_binds_to_archived_jpeg(src_path, final_file, stored):
                    # The JPEG on disk matches the stored hash — but that
                    # hash was filed under this JXL's NAME. Only the
                    # content-binding check sees the JXL's own bytes, and
                    # it just failed: photo.jxl was swapped for a different
                    # same-named file that was never archived. Fail closed.
                    _delete_stats["kept"] += 1
                    logger.warning(
                        f" KEEP (archived JPEG matches, but this JXL is NOT the "
                        f"file it was recovered from — swapped or replaced "
                        f"same-named JXL) | {src_path.name}")
                    _note_kept_line(result[0], f" KEEP (archived JPEG matches, but this JXL is NOT the "
                        f"file it was recovered from — swapped or replaced "
                        f"same-named JXL) | {src_path.name}")
                    continue
                logger.debug(f" provenance OK (MD5) | {src_path.name}")
        elif STORE_MD5 and DELETE_SOURCE_REQUIRE_MD5 and not decode:
            if src_md5 is None or read_md5_db(final_file) is None:
                _delete_stats["kept"] += 1
                logger.warning(f" KEEP (MD5 not confirmed) | {src_path.name}")
                _note_kept_line(result[0], f" KEEP (MD5 not confirmed) | {src_path.name}")
                continue
        if not decode:
            # Encode direction: structural validity is not enough — the
            # JXL must also carry jbrd, otherwise the original JPEG can
            # never be recovered bit-exactly (README's promise). This
            # check is INDEPENDENT of MD5 storage (--no-md5 must not
            # weaken it).
            if final_file.suffix.lower() == '.jxl':
                _jb = _jbrd_box_state(final_file)
                if _jb is None:
                    _delete_stats["kept"] += 1
                    logger.warning(f" KEEP (the output could not be read to check its "
                                   f"jbrd box: cannot tell whether the JPEG is "
                                   f"recoverable) | {src_path.name}")
                    _note_kept_line(result[0], f" KEEP (the output could not be read to check its "
                                   f"jbrd box: cannot tell whether the JPEG is "
                                   f"recoverable) | {src_path.name}")
                    continue
                if not _jb:
                    _delete_stats["kept"] += 1
                    logger.warning(f" KEEP (output has no jbrd box; JPEG not recoverable) | {src_path.name}")
                    _note_kept_line(result[0], f" KEEP (output has no jbrd box; JPEG not recoverable) | {src_path.name}")
                    continue
                # THE real gate: a jbrd JXL can pass every check above and
                # still fail djxl --reconstruct_jpeg — e.g. v2.0.0-v2.0.3
                # wrote XMP markers into jbrd containers, breaking
                # reconstruction for sources that had XMP. The source may
                # only be deleted when the reconstruction ACTUALLY
                # reproduces its bytes. With djxl < 0.12 the test cannot
                # run, and an unverifiable output must block deletion.
                if _tool_at_least("djxl", 0, 12):
                    if not _jxl_reconstructs_to(final_file, src_path):
                        _delete_stats["kept"] += 1
                        logger.warning(
                            f" KEEP (djxl --reconstruct_jpeg does not reproduce "
                            f"this JPEG: this JXL is damaged or is the archive of "
                            f"another JPEG; --repair-jbrd only fixes markers "
                            f"written by v2.0.0-v2.0.3) | {src_path.name}")
                        _note_kept(result[0], NP_PIXELS, "djxl --reconstruct_jpeg does "
                                   "not reproduce this JPEG")       # fix pass 3 (D7)
                        _note_kept_line(result[0], f" KEEP (djxl --reconstruct_jpeg does not reproduce "
                            f"this JPEG: this JXL is damaged or is the archive of "
                            f"another JPEG; --repair-jbrd only fixes markers "
                            f"written by v2.0.0-v2.0.3) | {src_path.name}")
                        continue
                else:
                    _delete_stats["kept"] += 1
                    logger.warning(f" KEEP (djxl<0.12: bit-exact recovery cannot be verified) | {src_path.name}")
                    _note_kept_line(result[0], f" KEEP (djxl<0.12: bit-exact recovery cannot be verified) | {src_path.name}")
                    continue
        if decode and not was_skipped and str(src_path) in _auto_repaired:
            # The JPEG came from a repaired COPY, not from this JXL: the
            # archive is still broken (v2.0.0-v2.0.3 marker damage) and
            # this run never proved THIS file can recover the original
            # JPEG — the recovered JPEG's metadata bytes differ by design.
            # Fail closed.
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (decoded from an auto-repaired copy; heal the "
                           f"archive with --repair-jbrd before --delete-source) | {src_path.name}")
            _note_kept_line(result[0], f" KEEP (decoded from an auto-repaired copy; heal the "
                           f"archive with --repair-jbrd before --delete-source) | {src_path.name}")
            continue
        if decode and not was_skipped and not result[3]:
            # T1 (rc7): an archive is deleted only when the JPEG rebuilt from
            # it matched its checksums.md5 line THIS run (result[3]). djxl's
            # exit 0 is no proof, even with --reconstruct_jpeg: djxl 0.12 and
            # 0.11 rebuild ANOTHER JPEG, with exit 0, from an archive cjxl 0.13
            # wrote with its defaults (#669; 4 of 7 probed). Without the line
            # (another program's archive, a .jxl copied alone) or with
            # --no-verify, nothing proves the original came back: keep.
            _delete_stats["kept"] += 1
            if not _tool_at_least("djxl", 0, 12):
                _why_kept = "djxl<0.12 and recovery not MD5-verified"
            elif read_md5_db(src_path) is not None:
                _why_kept = ("the recovered JPEG was not compared with its checksums.md5 "
                             "line (--no-verify)")
            else:
                _why_kept = ("no checksums.md5 line proves the recovered JPEG is the "
                             "original — djxl 0.11/0.12 can rebuild another JPEG with "
                             "exit 0; delete the JXL by hand once you have checked it")
            logger.warning(f" KEEP ({_why_kept}) | {src_path.name}")
            _note_kept_line(result[0], f" KEEP ({_why_kept}) | {src_path.name}")
            continue
        if status == "same":
            # Not a file this run wrote: the person's own, compared a while ago
            # and theirs to change since. Compared again with the checksum line.
            try:
                _now = md5_of_file(final_file)
            except OSError:
                _now = None
            if _now is None or _now != read_md5_db(src_path):
                _delete_stats["kept"] += 1
                logger.warning(f" KEEP (the JPEG that was there changed during the run) | {src_path.name}")
                _note_kept_line(result[0], f" KEEP (the JPEG that was there changed during the run) | {src_path.name}")
                continue
        if not _verify_file_integrity(final_file):
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (output failed integrity check) | {src_path.name}")
            _note_kept_line(result[0], f" KEEP (output failed integrity check) | {src_path.name}")
            continue
        if not _flush_to_disk(final_file):
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (output could not be flushed to disk) | {src_path.name}")
            _note_kept_line(result[0], f" KEEP (output could not be flushed to disk) | {src_path.name}")
            continue
        if _source_changed_since_read(src_path):
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (source changed since this run read it (edited or re-exported during the run?) — the version on disk now may not be the one archived; the next run judges it) | {src_path.name}")
            _note_kept_line(result[0], f" KEEP (source changed since this run read it (edited or re-exported during the run?) — the version on disk now may not be the one archived; the next run judges it) | {src_path.name}")
            continue
        if _interrupted():
            # Read again right before the delete (#702, review N1).
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (interrupted with Ctrl+C) | {src_path.name}")
            _note_kept_line(result[0], f" KEEP (interrupted with Ctrl+C) | {src_path.name}")
            continue
        try:
            _verb = _let_source_go(src_path, [str(final_file)])
            deleted += 1
            _delete_stats["deleted"] += 1
            if was_skipped:
                _delete_stats["deleted_archived"] += 1
                deleted_skipped += 1
                if _verb == "DELETED":
                    logger.info(f" DELETED source (already archived) | {src_path.name}")
            else:
                logger.info(f" DELETED source | {src_path.name}")
        except OSError as e:
            # PermissionError is common on Windows (AV, Explorer preview,
            # open viewer) — warn and continue instead of killing the batch.
            _delete_stats["kept"] += 1
            if not _ASIDE:              # else said once, with its answer
                logger.warning(f" KEEP (could not delete source) | {src_path.name}: {e}")
            _note_kept_line(result[0], f" KEEP (could not delete source) | {src_path.name}: {e}")
    if deleted and not _ASIDE:
        _sk = f" ({deleted_skipped} already archived)" if deleted_skipped else ""
        logger.info(f" -> Deleted {deleted} source file(s){_sk}")


def _prov_src_root(args):
    """The folder this run's sources live in (see _run_collapses_structure)."""
    return args.input.parent if args.input.is_file() else args.input


def _lineless_archive_refusal(jxl_path: Path, jpeg_path: Path, decode: bool) -> Optional[str]:
    """Why an overwrite across a lossless JPEG archive that has NO checksums.md5
    line must be refused (#557), or None.

    A missing line used to be no evidence at all, so a lossless archive whose
    db was deleted, left behind when only the .jxl files were copied, or
    written with --no-md5 was overwritten by any same-named JPEG — though it
    may be that photo's only copy. The archive is its own evidence: djxl
    --reconstruct_jpeg gives back the JPEG it holds. Refused when that ran and
    gave bytes other than jpeg_path's (another photo, or this one edited since:
    what a recorded line refuses too), when jpeg_path cannot be hashed, and
    (the owner's decision #10, 2.31.1-dev7) when the reconstruction could not
    run or failed (djxl < 0.12, a timeout, a damaged archive): nothing then
    proves the overwrite safe, and the archive may be that photo's only copy.
    None only when it gives jpeg_path back. A dry run never calls this (it
    runs no subprocess: _foreign_overwrite_filter says it would check).
    """
    rec = _jxl_reconstruct_md5(jxl_path)
    if rec is None:
        return ("could not rebuild the archive to compare (djxl --reconstruct_jpeg did "
                "not run or failed, and no checksum is recorded) — nothing proves the "
                "existing file may be replaced")
    try:
        if md5_of_file(jpeg_path) == rec:
            return None
    except OSError as e:
        return f"could not hash {jpeg_path.name} ({e})"
    if decode:
        return ("the existing JPEG is not the one this JXL holds (no checksum "
                "recorded, and djxl --reconstruct_jpeg gives other bytes) — another "
                "photo, or a copy edited since")
    return ("it is the lossless archive of a DIFFERENT JPEG (no checksum recorded, "
            "and djxl --reconstruct_jpeg does not give this source back from it) — "
            "if this is the same photo edited since, rename the edited JPEG, or move the "
            "old .jxl to another folder first (do not delete it while its own JPEG is "
            "gone)")


def _damaged_output_why(out) -> Optional[str]:
    """#619 (review 261110 item 1.3): an existing output this run refuses to
    write over may simply be BROKEN — what a crash or a power cut leaves.
    The refusal then said "another source" / "not the file the checksum was
    recorded for", and the user had to guess. Only the wording changes: the
    file is refused either way."""
    try:
        if _path_state(out) == _PATH_PRESENT and not _verify_file_integrity(out):
            return ("the existing output is DAMAGED (it fails the integrity check — "
                    "truncated by a crash or a power cut?): check it, delete it and "
                    "re-run")
    except OSError:
        pass
    return None


def _export_over_master_why(src, out, info):
    """Why the JPEG/PNG `src` must not be converted over the existing JXL
    `out`, because it is an export made from a JXL, or None (#804, #1113).
    `info`: the JXL's marks (_read_source_markers_batch). Neither --overwrite
    nor the guard's setting lifts it; both filters ask it, for a pair that
    would be written. The source's XMP is read in Python, its headers only.

      * a resized, sharpened or colour-converted export (jxlphoto-derived)
        never replaces a JXL, unless that JXL was itself made from this very
        file and the same recipe (it keeps the label, a master never has one):
        the export made again in a work folder;
      * a plain export (jxlphoto-src) never replaces the JXL it names, by path
        or by content, nor one whose record names another picture (reached
        with the overwrite guard off only), nor one that names no source at all:
        another program's, and perhaps the very one, its folder renamed and its
        bytes changed since (menu 6, a rating).
    A source whose XMP cannot be read for it is "cannot tell": refused when
    the JXL carries no marker of this source either."""
    mine = _provenance_ok(info, src, PROVENANCE_CHECK)
    derived = _image_xmp_mentions(src, DERIVED_XMP_PREFIX.encode("ascii"))
    if derived is None:
        return None if mine else ("cannot tell whether this source is an export of that JXL "
                                  "(its XMP could not be read) — left as it is")
    if derived:
        own_label = info.get("derived")
        if own_label and mine and own_label in _derived_labels_of(src):
            return None
        return ("this source is a resized, sharpened or colour-converted copy made from a "
                "JXL (jxlphoto-derived): converting it would replace that JXL with the "
                "smaller copy — never done, even with --overwrite")
    if not _image_xmp_mentions(src, SRC_PREFIX.encode("ascii")):
        return None             # the user's own file
    back = (((info.get("src") or info.get("srcsum")) and not mine)
            or _image_xmp_mentions(src, (SRC_PREFIX + _source_path_id(out)).encode("ascii")))
    if not back:
        try:
            back = _image_xmp_mentions(
                src, (SRCSUM_PREFIX + _file_content_id(out)).encode("ascii"))
        except OSError:
            back = True         # cannot tell
    if back:
        return ("this source is an export OF that JXL (its jxlphoto-src names it): "
                "converting it would replace the master with a re-encode of its "
                "own export — never done, even with --overwrite")
    if not (info.get("src") or info.get("srcsum") or info.get("derived")):
        return ("this source is an export made from a JXL, and that JXL names no source: it can "
                "be the very one, changed since — never done, even with --overwrite. If it is "
                "another one, move it to another folder first")
    return None


def _src_ids_of(path) -> tuple:
    """The path ids a JPEG or PNG's XMP names (jxlphoto-src); () when none or
    not readable."""
    ids = []
    _image_xmp_find(path, lambda data: ids.extend(
        re.findall(SRC_PREFIX.encode("ascii") + rb"([0-9a-f]{16})", data)))
    return tuple(i.decode("ascii") for i in ids)


def _derived_labels_of(src) -> list:
    """The recipes a JPEG/PNG's XMP names (jxlphoto-derived:<recipe>), whole:
    "q9" is not "q92"."""
    labels = []

    def collect(data):
        labels.extend(html.unescape(m.decode("utf-8", "replace")).strip() for m in re.findall(
            re.escape(DERIVED_XMP_PREFIX.encode("ascii")) + rb"([^<]*)", data))
    _image_xmp_find(src, collect)
    return labels


def _set_new_export(parser, args) -> None:
    """The run's NEW_EXPORT: the flag, else the script's own value."""
    global NEW_EXPORT
    if args.new_export is not None:
        NEW_EXPORT = args.new_export
    if NEW_EXPORT not in ("refuse", "replace"):
        parser.error(f"NEW_EXPORT = {NEW_EXPORT!r}: use 'refuse' or 'replace'")
    if NEW_EXPORT == "replace" and DELETE_SOURCE:
        parser.error("--new-export replace (or NEW_EXPORT) cannot be combined with "
                     "--delete-source (or DELETE_SOURCE = True): a run that takes an older "
                     "archive out of the library deletes no original")
    yes, step = args.new_export_yes, args.new_export_step
    if yes is not None and (yes < 1 or NEW_EXPORT != "replace"):
        parser.error("--new-export-yes takes the number of JXLs that a run named, and only "
                     "beside --new-export replace")
    if step is not None and not re.fullmatch(r"\d{1,9}:\d{1,9}", step):
        parser.error("--new-export-step is the wizard's own word: N:OF")
    _NEW_EXPORT_STEP.update(others=tuple(map(int, step.split(":"))) if step else (0, 0), yes=yes)


# Why a JPEG is not taken as the photo of its JXL exported again: the codes that stand in
# [ ] behind _AGAIN_NOT, before the words. The window has words of its own for each
# (gui/routine.py), so a new reason is a new code here and there.
NEW_EXPORT_WHY = (
    "own_copy", "no_archive", "other_line", "size_unread", "no_time", "other_time", "other_size",
    "other_scene", "not_compared", "not_movable", "cloud", "name_too_long", "unread", "changed",
    "damaged", "most", "only_data")
_AGAIN_NOT = "Not taken as that photo exported again"
_MOST_AT_ONCE = 10          # so many, and over half of the step: nobody watches, nothing is replaced


def _turned_or_same_size(src: Path, theirs):
    """None when two JPEGs hold the same number of pixels each way, else the
    quarter turns (1 and 3) that may make them so, or [code, words] when none
    does: the web and the print JPEG of one photo are two files to keep."""
    a, b = _common._jpeg_size(src), _common._jpeg_size(theirs)
    if a is None or b is None:
        return ["size_unread", "the size of one of the two cannot be read"]
    if a == b:
        return None
    if a == b[::-1]:
        return (1, 3)
    words = (f"it has {a[0]} x {a[1]} pixels, the JPEG in that JXL {b[0]} x {b[1]}: another size of "
             f"a photo is no new export of it, keep it under a name or in a folder of its own")
    return ["other_size", words]


def _same_moment(mine, theirs) -> bool:
    """Do two pictures name one capture time, to the last digit both write?
    A fraction of a second that only one of them has is no yes."""
    def exact(m):
        return m[0], None if m[1] is None else m[1].rstrip("0")
    return bool(mine) and bool(theirs) and {exact(m) for m in mine} == {
        exact(m) for m in theirs} and len({exact(m) for m in mine}) == 1


def _other_export_why(src: Path, out: Path):
    """(code of NEW_EXPORT_WHY, words, None) when the JPEG `src` is no new export of the
    photo whose exact archive the JXL `out` is, as far as time, size and scene can tell; else
    ("", "", {"md5": of the JPEG in `out`, "only_data", "exact"}). Writes nothing."""
    if _made_here(src):
        return "own_copy", "the JPEG is itself a copy this toolkit made, or its XMP cannot be read", None
    data = _jxl_rebuilt_jpeg(out)
    if not data:
        return "no_archive", "that JXL does not give its JPEG back, so it is no exact archive", None
    held, line = hashlib.md5(data).hexdigest(), read_md5_db(out)
    if line is not None and line.lower() != held and not _line_is_the_jxls_own_md5(out, line):
        return "other_line", "that JXL gives back another JPEG than its checksum line names", None
    with open(src, "rb") as f:
        same = _common._jpeg_picture_sum(f)
    same = same is not None and same == _common._jpeg_picture_sum(io.BytesIO(data))
    fd, tmp = _common._new_file_in(TEMP_DIR or tempfile.gettempdir(), "jxlexport_", ".jpg")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        theirs = _common._picture_moments(tmp)
        turns = _turned_or_same_size(src, tmp)
    finally:
        _common._unlink_own_temp(tmp)
    del data
    mine = _common._picture_moments(src)
    if not mine or not theirs:
        return "no_time", "one of the two names no capture time, or both", None
    if not _same_moment(mine, theirs):
        return "other_time", (f"it was taken {_common._moment_words(mine[0])}, the photo in that JXL "
                              f"{_common._moment_words(theirs[0])}"), None
    if isinstance(turns, list):
        return *turns, None
    why, certain = "", same             # (the same picture bit for bit needs no look at its scene)
    for turn in () if same else turns or (0,):          # a photo turned since: either way round
        why, certain = _common._other_scene_why(
            lambda: _orient_upright(_turned(_image_pixels(src), turn), _jxl_orientation(out) or 1),
            lambda: _common._jxl_picture(_G, out))
        if certain and not why:
            break
    if why or not certain:
        return ("other_scene", why, None) if why else (
            "not_compared", "their pictures could not be compared", None)
    return "", "", {"md5": held, "only_data": same, "exact": bool((mine[0][1] or "").strip("0"))}


def _new_export_refusal(src: Path, out: Path):
    """None when the JPEG `src` is a new export of the photo whose exact
    archive the JXL `out` is (_other_export_why), and `out` can be set aside
    (then _NEW_EXPORTS knows it); else (code of NEW_EXPORT_WHY, words). Writes
    nothing."""
    st, new_md5 = _stat_identity(out), md5_of_file(src)
    why, words, facts = _other_export_why(src, out)
    if why:
        return why, words
    with _ASIDE_RUN_LOCK:
        run = _aside_run_for(out)
        why, rel = _common._aside_outer_why(out, run.folder, *run.asked)
        # Its line goes with it: checksums.md5 and its lock lie beside it there.
        if not why and _common._utf16_units(os.path.join(
                run.folder, os.path.dirname(rel), CHECKSUMS_FILENAME + ".lock")
                ) > _common._ASIDE_PATH_MAX:
            why = "name_too_long"
    if why:
        return (why if why in NEW_EXPORT_WHY else "not_movable",
                f"that JXL cannot be set aside: {_common.ASIDE_WHY[why]}")
    try:
        sha = hashlib.sha256()
        with open(out, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                sha.update(chunk)
    except OSError as e:
        return "unread", f"that JXL could not be read ({e})"
    if st is None or _stat_identity(out) != st:
        return "changed", "that JXL changed while it was looked at"
    _NEW_EXPORTS[os.path.normcase(str(out))] = {
        "src": src, "out": out, "rel": rel, "sha256": sha.hexdigest(), "stat": st,
        "new_md5": new_md5, **facts}
    return None


def _turned(a, quarters):
    import numpy as np
    return np.rot90(a, quarters) if quarters else a


def _aside_run_for(out: Path):
    """The set-aside folder of this run for what lies on `out`'s volume. The
    caller holds _ASIDE_RUN_LOCK. Raises OSError."""
    runs = _ASIDE_RUN.setdefault("runs", {})
    where = str(out.parent)
    if where not in runs:
        new = _common._AsideForRun(_G, where)       # one for each volume
        runs[where] = next((r for r in runs.values() if r.base == new.base), new)
    return runs[where]


def _set_old_archive_aside(out: Path):
    """The step right before a new export's JXL takes its place: the old one,
    held and still the one that was looked at, is renamed into the set-aside
    folder, its checksum line with it. None (also when there is nothing to do),
    or why it could not be done: then it is where it was, or the words say
    where it is."""
    e = _NEW_EXPORTS.get(os.path.normcase(str(out)))
    if e is None:
        return _take_waiting_lines(out)
    if e.get("place"):
        return None
    _why = _common._landing_problem(_G, out)
    if _why:
        return _why
    db = out.parent / CHECKSUMS_FILENAME
    with _ASIDE_RUN_LOCK:
        try:
            # Asked before anything moves, or a folder is made for it: its line
            # must be able to follow.
            lines = _checksum_lines_of(out)
            if lines:
                _checksums_patiently(db, lambda: _checksums_changeable(db))
            run = _aside_run_for(out)
            run.open()
            with _common._aside_hold(out, delete=True) as held:
                st = held.stat()
                sha = _common._aside_sha256(held).hexdigest()
                if (st.st_size, st.st_mtime_ns) != e["stat"] or sha != e["sha256"]:
                    return "it changed after this run looked at it"
                if st.st_nlink > 1:
                    return _common.ASIDE_WHY["second_name"]
                # That a run had put it back is used up now, before it leaves: whoever puts
                # it back by hand later has the last word, whatever became of the folders.
                if e.get("went"):
                    _common._aside_line(*e["went"], "mended_done")
                _common._aside_rename(
                    held, e["rel"], run.folder, run.journal, st, sha256=sha, full=str(out),
                    kind="jxl", reason=_common.ASIDE_NEW_EXPORT, holds_md5=e["md5"],
                    lines=lines, new=str(e["src"]), new_volume=_volume_of(e["src"]),
                    new_md5=e["new_md5"])
        except OSError as x:
            return f"the JXL of the export before it could not be set aside ({x}); it stays"
        e["place"], e["lines"], e["journal"] = Path(run.folder) / e["rel"], lines, run.journal
        # The new JXL must never stand under the old one's line. Whatever goes
        # wrong from here on, the old one goes back or its place is named.
        try:
            if lines:
                _edit_checksum_lines(e["place"], add=lines)
                _edit_checksum_lines(out, drop=True)
        except BaseException as x:
            _old_archive_back(out)
            if not isinstance(x, Exception):
                raise
            return (f"the line of the export before it could not be taken out of {db} ({x}); "
                    + ("the old JXL is back in its place" if not e.get("place") else
                       f"the old JXL lies whole in {e['place']}"))
        # The last line before the swap. A run that ends behind it, without "replaced", may have
        # put the new JXL there or not: nobody puts the older one back by itself then.
        try:
            run.journal.write("landing", source=e["rel"])
        except OSError as x:
            _old_archive_back(out)
            return f"the journal of the set-aside folder could not be written ({x})"
    # What this run planned over is no longer there: from here on the place is
    # an empty one, and a file that appears in it is never replaced.
    _planned_outputs[os.path.normcase(os.path.abspath(str(out)))] = None
    return None


def _volume_of(path):
    """The number of the disk `path` lies on, for a line of the journal; None: not known."""
    try:
        return os.stat(path).st_dev
    except OSError:
        return None


def _take_waiting_lines(out: Path):
    """The same step where an earlier run was stopped between the two
    (_say_unfinished_new_exports): the old JXL lies in its folder already, its
    checksum line may still be here. None, or why the new JXL may not take the
    name yet."""
    place = _UNFINISHED_EXPORTS.get(os.path.normcase(str(out)))
    if place is None:
        return None
    try:
        lines = _checksum_lines_of(out)
        if lines:
            if not _checksum_lines_of(place):
                _edit_checksum_lines(place, add=lines)
            _edit_checksum_lines(out, drop=True)
    except OSError as x:
        return (f"checksums.md5 still holds the line of the older JXL, which lies whole in {place}, "
                f"and cannot be changed ({x})")
    _waiting_journal(place, "landing")
    return None


def _waiting_journal(place, at) -> None:
    """A line about the older JXL at `place`, which an earlier run left there, into the
    journal of its folder. It can't be written: a later run asks once more, nothing else."""
    with contextlib.suppress(OSError, StopIteration, ValueError):
        folder = next(p for p in place.parents if os.path.lexists(p / _common.ASIDE_JOURNAL))
        _common._aside_line(folder, os.path.relpath(place, folder), at)


def _old_archive_back(out: Path) -> None:
    """The new JXL did not reach its place: the old one goes back there, when
    the place is still free. Where it lies is said when it cannot."""
    waited = _UNFINISHED_EXPORTS.get(os.path.normcase(str(out)))
    if waited is not None:
        _waiting_journal(waited, "not_landed")
    e = _NEW_EXPORTS.get(os.path.normcase(str(out)))
    if e is None or not e.get("place"):
        return
    with _ASIDE_RUN_LOCK:
        try:
            run = _aside_run_for(out)
            why, _new = _common._aside_one_back(
                _G, run.folder, run.base, e["rel"],
                [{"kind": "jxl", "sha256": e["sha256"], "lines": e["lines"]}], run.journal)
        except Exception as x:          # the disk has the word
            why = None if _path_state(out) == _PATH_PRESENT and (
                _path_state(e["place"]) == _PATH_ABSENT) else f"{type(x).__name__}: {x}"
        if why:
            with contextlib.suppress(OSError):
                e["journal"].write("not_landed", source=e["rel"])
            logger.error(f"  The older JXL of {out.name} could not go back to its place ({why}): it "
                         f"lies whole in {e['place']}")
        else:
            e["place"] = None
            if e.get("went"):
                with contextlib.suppress(OSError):      # (as it was: a run put it back, this one)
                    e["journal"].write("mended", source=e["rel"])


def _new_export_landed(out: Path) -> None:
    """The new JXL is at its place: the journal says so, and so does the log."""
    key = os.path.normcase(str(out))
    waited = _UNFINISHED_EXPORTS.pop(key, None)
    if waited is not None:
        _waiting_journal(waited, "replaced")        # what the stopped run would have written
    e = _NEW_EXPORTS.get(key)
    if e is None or not e.get("place"):
        return
    # First of all, and not under the lock of the run: another worker can hold that for long.
    try:
        e["journal"].write("replaced", source=e["rel"])
    except OSError as x:
        logger.warning(f"  the journal of {e['place'].parent} could not be written ({x})")
    with _ASIDE_RUN_LOCK:
        _ASIDE_RUN["count"] = _ASIDE_RUN.get("count", 0) + 1
        _ASIDE_RUN["data"] = _ASIDE_RUN.get("data", 0) + bool(e["only_data"])
    logger.info(f"  NEW EXPORT | {out.name}: the same {'moment' if e['exact'] else 'second'} and "
                f"the same scene as the export before it, whose JXL was set aside whole, the only "
                f"file that still gives that older JPEG back"
                f"{'; only the data changed (rating, keywords)' if e['only_data'] else ''} | {e['place']}")


def _dry_new_export(out) -> str:
    return (" | would be REPLACED: the old one is set aside"
            if os.path.normcase(str(out)) in _NEW_EXPORTS else "")


def _close_aside_run() -> None:
    with _ASIDE_RUN_LOCK:
        for run in _ASIDE_RUN.get("runs", {}).values():
            run.close()


def _mend_cut_exports(args, packs, dry=False) -> None:
    """At the start of every run that reads a folder, before it looks for photos: an older
    JXL that a cut run left in the set-aside folder goes back when its JPEG is gone
    (_common._aside_mend_cut). `packs`: this run may make JXLs of JPEGs, so what goes to that
    place in its own plan counts as the JPEG, and the folder it fills is one it reads."""
    if args.input is None or not args.input.is_dir():
        return
    _CUT_EXPORTS.update(_common._aside_mend_cut(
        _G, *_read_and_filled(args, packs),
        lambda: [(s, o) for s, o in _planned_pairs(args, read_markers=False)
                 if o.suffix.lower() in JXL_EXTS] if packs else [],
        dry=dry, uses=NEW_EXPORT == "replace"))


def _read_and_filled(args, packs) -> tuple:
    """([the folder a run with these arguments reads], [the one it fills with JXLs, where it was
    named]). The wizard asks it too, for the lines of a list."""
    return [args.input], ([args.output] if packs and args.output is not None
                          and args.mode in (0, 2) else [])


def _went_back(src: Path, out: Path):
    """(set-aside folder, path below it) from which a run put the older JXL `out` back by itself,
    when the new export that a stopped run had begun is this very JPEG, `src`, byte for byte: then
    this run ends what was begun, with the option or without it, and the older one is set aside once
    more. "" when it went back so, but for another file than `src`; None: it did not, or its owner
    put it back since (_common._aside_undo_cut)."""
    old, new, folder = _CUT_EXPORTS.get("went", {}).get(_common._aside_place_key(out),
                                                        (None, None, None))
    try:
        if not old or DELETE_SOURCE or hashlib.sha256(out.read_bytes()).hexdigest() != old:
            return None
        return folder if new and new == md5_of_file(src) else ""
    except OSError:
        return None


def _would_be_a_new_export(src: Path, out: Path) -> bool:
    """Would --new-export replace take it? Asked for the advice only."""
    yes = False
    with contextlib.suppress(Exception):
        yes = _new_export_refusal(src, out) is None
    _NEW_EXPORTS.pop(os.path.normcase(str(out)), None)
    return yes


def _say_unfinished_new_exports(pairs) -> None:
    """A run that was killed between the two steps left the place of a JXL
    empty and the old one in the folder. This run, with the option or without
    it, finds the name free and makes the new one; it says what it found, and
    the old checksum line leaves right before the new file comes
    (_take_waiting_lines)."""
    free = [out for _s, out in pairs if _path_state(out) == _PATH_ABSENT]
    bases, waiting, shut = {}, {}, set()
    for out in free:
        try:
            folder = str(out.parent)
            if folder not in bases:
                bases[folder] = _common._aside_base(_common._plain_path(folder) or folder)
            base = bases[folder]
            if base not in waiting:
                waiting[base], closed = _common._aside_waiting(base)
                shut.update(closed)
            hit = waiting[base].get(os.path.normcase(_common._aside_shown(out, base)))
        except (OSError, ValueError):
            bases.setdefault(str(out.parent), str(out.parent))
            continue
        if hit is None:
            continue
        place = Path(hit[0]) / hit[1]
        logger.warning(f"NEW EXPORT | {out.name}: an earlier run was stopped after it had set "
                       f"the old JXL aside and before the new one was in place. The new one is "
                       f"made now; the old one is whole in {place}")
        _UNFINISHED_EXPORTS[os.path.normcase(str(out))] = place
    for folder in () if _CUT_EXPORTS.get("shut") else sorted(shut):     # (said at the start)
        logger.warning(f"{folder} cannot be looked into: whether an older JXL waits in there is "
                       f"not known")


def _new_exports_of(candidates, workers) -> list:
    """[(src, out, why refused, code)] of the (src, out, why) an exact archive of
    another JPEG would refuse, without those that are the same photo exported
    again (_new_export_refusal), which this run replaces."""
    from concurrent.futures import ThreadPoolExecutor
    if not candidates:
        return []
    logger.info(f"--new-export replace: comparing {len(candidates)} JPEG(s) with the export "
                f"their JXL holds...")

    def ask(c):
        try:
            return _new_export_refusal(c[0], c[1])
        except Exception as e:          # cannot tell = refused as before
            return "not_compared", f"it could not be compared ({type(e).__name__}: {e})"
    said = [None] * len(candidates)
    prog = _common._batch_read_state(_G, "The same time and scene?", len(candidates))
    with ThreadPoolExecutor(max_workers=max(1, min(4, workers, len(candidates)))) as pool:
        futures = {pool.submit(ask, c): i for i, c in enumerate(candidates)}
        try:
            for done, fut in enumerate(_as_completed(futures), 1):
                said[futures[fut]] = fut.result()
                _common._batch_read_tick(_G, prog, done)
        except BaseException:           # a Ctrl+C in the planning stops at once
            pool.shutdown(wait=False, cancel_futures=True)
            raise
    refused = []
    for (s, o, w), why in zip(candidates, said):
        if why:
            damaged = _damaged_output_why(o)
            code, words = ("damaged", "that JXL is damaged") if damaged else why
            refused.append((s, o, f"{damaged or w}. {_AGAIN_NOT} [{code}]: {words}", code))
    if len(refused) < len(candidates):
        logger.info(f"--new-export replace: {len(candidates) - len(refused)} JXL(s) hold an "
                    f"export of the same time, size and scene: each is set aside whole, then the "
                    f"new one takes its place")
    return refused


def _too_many_at_once(pairs) -> list:
    """The rule for a run that nobody watches: when the JXLs that new exports would push out are
    ten or more, and over half of those there are, none is replaced. More often than a
    person who exports nearly everything again it is a program that writes into the
    JPEGs, every night. The step is this run: every JXL that exists for one of its photos
    (`pairs`); in the wizard the whole folder list (_NEW_EXPORT_STEP). A person
    says yes with --new-export-yes N, to up to N. Returns them as _new_exports_of does."""
    mine = [e for _s, o in pairs if (e := _NEW_EXPORTS.get(os.path.normcase(str(o))))]
    n = len(mine) + _NEW_EXPORT_STEP["others"][0]
    if not mine or n < _MOST_AT_ONCE:
        return []
    of = sum(_path_state(o) == _PATH_PRESENT for _s, o in pairs) + _NEW_EXPORT_STEP["others"][1]
    if 2 * n <= of:
        return []
    if n <= (_NEW_EXPORT_STEP["yes"] or 0):
        logger.info(f"--new-export-yes {_NEW_EXPORT_STEP['yes']}: {n} of {of} JXLs are replaced")
        return []
    data = sum(e["only_data"] for e in mine)
    logger.error(
        f"NOT REPLACED: {n} of the {of} JXLs of this step hold an export before the one that is there"
        + (f"; of the {len(mine)} here only the photo's data changed in {data} (rating, keywords)"
           if data else "") + ". So many at once can be a program that writes into the photos, "
        "so all of them stay as they are, JPEG and JXL.")
    refused = []
    for e in mine:
        code = "only_data" if e["only_data"] else "most"
        refused.append((e["src"], e["out"], (
            f"it holds the export before this one. {_AGAIN_NOT} [{code}]: "
            + ("only the photo's data changed (rating, keywords), and " if e["only_data"] else "")
            + f"{n} of the {of} JXLs of this step would be replaced at once; if they were "
            f"exported again, --new-export-yes {n}, by hand"), code))
        _NEW_EXPORTS.pop(os.path.normcase(str(e["out"])), None)
    for s, o, _w, _c in refused[:10]:
        logger.error(f"    {s}")
        logger.error(f"      -> {o}")
    if len(refused) > 10:
        logger.error(f"    ... and {len(refused) - 10} more")
    logger.error(f"  If you did export them again: run it once by hand with --new-export-yes {n} "
                 f"(a preset: jxl_photo.py --run-preset NAME --new-export-yes {n}). The older JXLs are "
                 f"set aside whole, as ever.")
    logger.error("  Until then this holds only while they are ten or more and over half: with more "
                 "photos in the step a later run replaces them, and sets the older ones aside.")
    return refused


def _foreign_overwrite_filter(pairs, decode_lossless, would_write, dry_run=False,
                              explicit_overwrite=False, lossless_route=False, workers=1):
    """The half of _provenance_filter that runs when this run does NOT delete
    in a collapsing mode: drop every pair this run is about to OVERWRITE onto
    an existing output that is provably ANOTHER source's.

    "Without deletion an overwrite is recoverable" holds for the NEW source
    only: the existing output may be the archive of a photo an earlier run
    already deleted, and then a plain --sync/--overwrite run destroyed its only
    copy (#268's missing half; T3 of the 2026-10-08 audit, reproduced with a
    lossless JPEG archive). Provably another source's:
      * a provenance marker naming a different file (lossy outputs carry one);
      * a lossless JPEG archive (jbrd, no XMP by design) whose recorded
        checksum is not this JPEG's — another photo, or this one edited since;
      * on the JXL -> JPEG recovery, an existing JPEG whose bytes are not the
        checksum this JXL recorded;
      * the same two without a recorded checksum, when djxl --reconstruct_jpeg
        gives other bytes (#557, _lineless_archive_refusal). A dry run runs no
        reconstruction: it only says how many a real run will check.
      * a marker-less JPEG/PNG at the output of a lossy JXL decode, unless
        --overwrite was given (#616): every JPEG/PNG this decode writes carries
        jxlphoto-src, so a marker-less one is the camera's own file.
      * (A-005, A-006, 2.31.1-dev7) an existing .jxl is asked for its jbrd box
        FIRST: an archive is judged by its checksum line, never a marker; a
        box that cannot be read is refused. On the lossless route
        (`lossless_route`: JPEG -> JXL transcode) a .jxl without a jbrd box
        is never this route's output: refused. On the convert route (JPEG/PNG
        -> JXL re-encode) a .jxl without the toolkit's marker is replaced only
        with --overwrite (`explicit_overwrite`), and never when the SOURCE is
        an export made from a JXL (_export_over_master_why).
    A hash that cannot be computed is a refusal (fail closed).

    would_write(src, out) -> bool is the run's own should_process; without it
    nothing is checked (direct callers that predate this keep their behaviour).
    """
    if would_write is None:
        return pairs, []
    targets = []
    for src, out in pairs:
        # Round 122 (U-31): an output that cannot be looked at is a target
        # (its marks unread = refused), never skipped as "absent".
        try:
            if _path_state(out) != _PATH_ABSENT and would_write(src, out):
                targets.append((src, out))
        except OSError:
            targets.append((src, out))
    if not targets:
        return pairs, []
    marks = _read_source_markers_batch(sorted({out for _s, out in targets}))
    refused = []
    exported = []       # (src, out, why, _went_back's folder): perhaps the same photo, exported again
    # (Only a run that packs sets the older JXL aside: no other takes the leave of
    # one that was stopped after it had, _went_back.)
    again = NEW_EXPORT == "replace" and lossless_route and not decode_lossless
    lineless = []       # (src, out, jxl, jpeg, decode): judged by reconstruction below
    _marker_refusal = False
    _original_refusals = 0      # #616: a marker-less JPEG/PNG, not another source's
    for src, out in targets:
        why = None
        info = marks.get(str(out)) or {"src": None, "srcsum": None}
        # The jbrd box of an existing .jxl, asked FIRST (A-006): a lossless
        # JPEG archive carries its JPEG's XMP as it is — a v2.0.0-2.0.3
        # archive the markers of its day, an export's archive the export's
        # own mark — so it is judged by its checksums.md5 line, never by a
        # marker. None = it could not be read.
        _out_jxl = out.suffix.lower() == ".jxl"
        _out_jb = _jbrd_box_state(out) if _out_jxl else False
        # A JPEG/PNG -> JXL pixel re-encode (the convert route), A-005.
        _convert_route = (_out_jxl and not decode_lossless and not lossless_route
                          and src.suffix.lower() not in JXL_EXTS)
        if decode_lossless:
            # The JXL -> JPEG recovery: the recorded checksum (or the
            # reconstruction) judges the existing JPEG, never a marker in it
            # — the strict filter's rule (A-006).
            stored = read_md5_db(src)
            if stored is not None:
                try:
                    if md5_of_file(out) != stored:
                        why = ("the existing JPEG is not the one this JXL holds "
                               "(checksum mismatch) — another photo, or a copy "
                               "edited since")
                except OSError as e:
                    why = f"could not hash the existing output ({e})"
            else:
                lineless.append((src, out, src, out, True))
        elif _out_jb is None:
            # A-013's family: a box that could not be read is "cannot tell"
            # — it may be a lossless JPEG archive, never "not one".
            why = ("it could not be read to tell whether it is a lossless JPEG "
                   "archive (jbrd) — locked by another program, or gone? Run again")
        elif _out_jb:
            stored = read_md5_db(out)
            if stored is not None:
                try:
                    if md5_of_file(src) != stored:
                        why = ("it is the lossless archive of a DIFFERENT JPEG (its "
                               "recorded checksum does not match this source) — if "
                               "this is the same photo edited since, rename the edited "
                               "JPEG, or move the old .jxl to another folder first (do "
                               "not delete it while its own JPEG is gone)")
                        began = (_went_back(src, out) if lossless_route and not again
                                 else None)
                        if again or began:
                            exported.append((src, out, why, began))
                            continue
                        if began == "" and _would_be_a_new_export(src, out):
                            why += (". A stopped run had set that JXL aside, and it went back: "
                                    "--new-export replace makes the new one")
                except OSError as e:
                    why = f"could not hash the source ({e})"
            elif lossless_route and not again and (began := _went_back(src, out)):
                exported.append((src, out, "it holds the export before this one", began))
            else:
                lineless.append((src, out, out, src, False))
        elif _out_jxl and lossless_route and src.suffix.lower() not in JXL_EXTS:
            # A-005: every JXL this route writes holds a jbrd box, so one
            # without it was never its output (the mirror of #616) — whatever
            # OVERWRITE_GUARD says. Marks that could not be read are named.
            why = (("its provenance markers could not be read (the exiftool batch "
                    "failed or stalled, or its XMP could not be parsed), and it is ")
                   if info.get("unread") else "") + (
                   "not a lossless JPEG archive: another program's JXL, a derivative "
                   "or an older master — the lossless transcode never writes over one")
        elif info.get("src") or info.get("srcsum"):
            if not _provenance_ok(info, src, PROVENANCE_CHECK):
                if OVERWRITE_GUARD:
                    why = ("it was made from a different source (its provenance "
                           "marker names another file)")
                    _marker_refusal = True
                else:
                    logger.warning(f"  OVERWRITE (overwrite guard off) | {out.name}: "
                                   f"its provenance marker names another source path")
        elif info.get("unread"):
            # X-A: a lossy output whose markers were never read is "cannot
            # tell", not "markerless" — it may name another photo, and once an
            # earlier run deleted that photo it is the only copy.
            if OVERWRITE_GUARD:
                why = ("its provenance markers could not be read (the exiftool batch "
                       "failed or stalled, or its XMP could not be parsed) — re-run once exiftool reads the folder "
                       "again")
            else:
                logger.warning(f"  OVERWRITE (overwrite guard off) | {out.name}: "
                               f"its provenance markers could not be read")
        elif (not explicit_overwrite and not _derivative_output()
              and src.suffix.lower() in JXL_EXTS
              and out.suffix.lower() in (".jpg", ".jpeg", ".png")):
            # #616: every JPEG/PNG this decode writes carries jxlphoto-src, so
            # a marker-less one is not ours — the camera's own JPEG beside the
            # master, say. The decoder's rule for an original TIFF master.
            why = ("it carries no jxlphoto-src marker, so it is not a file this "
                   "tool converted — it looks like an original JPEG/PNG. Convert "
                   "into another folder, or re-run with --overwrite to replace it "
                   "anyway")
            _original_refusals += 1
        elif _convert_route and not explicit_overwrite:
            # A-005, the owner's N-5: a JXL without the toolkit's marker was
            # not written by this route (every one it writes carries
            # jxlphoto-src): another program's file, a derivative, an older
            # master. Replaced only with --overwrite typed.
            why = ("it carries no jxlphoto-src marker, so it is not a JXL this tool "
                   "converted — another program's file, a derivative or an older "
                   "master. Convert into another folder, or re-run with --overwrite "
                   "to replace it anyway")
        if not why and _convert_route and not decode_lossless:
            # A-005, #1113: the source is an export made from a JXL: refused
            # even with --overwrite and with the guard off.
            why = _export_over_master_why(src, out, info)
        if why:
            refused.append((src, out, _damaged_output_why(out) or why))
    if lineless and dry_run and not again:
        logger.info(f" DRY | {len(lineless)} existing lossless archive(s) without a "
                    f"checksum line: a real run checks each with djxl --reconstruct_jpeg "
                    f"before overwriting it")
    elif lineless:
        logger.info(f"Overwrite guard: {len(lineless)} existing lossless archive(s) have "
                    f"no checksum line; checking each with djxl --reconstruct_jpeg...")
        for src, out, jxl, jpeg, decode in lineless:
            why = _lineless_archive_refusal(jxl, jpeg, decode)
            if why and again:
                exported.append((src, out, why, None))
            elif why:
                refused.append((src, out, _damaged_output_why(out) or why))
    refused += [(s, o, w) for s, o, w, _code in _new_exports_of(
        [x[:3] for x in exported], workers)]
    for _s, o, _w, began in exported:
        if began and (e := _NEW_EXPORTS.get(os.path.normcase(str(o)))):
            e["went"] = began
    at_once = [(s, o, w) for s, o, w, _code in _too_many_at_once(pairs)]
    if not refused and not at_once:
        return pairs, []
    _bad = {(os.path.normcase(str(s)), os.path.normcase(str(o))) for s, o, _w in refused + at_once}
    kept = [(s, o) for s, o in pairs
            if (os.path.normcase(str(s)), os.path.normcase(str(o))) not in _bad]
    if not refused:
        return kept, at_once            # said in words of its own
    _only_originals = _original_refusals == len(refused)
    if _only_originals:
        # #616: not another source's output — a JPEG/PNG this tool never
        # wrote (no jxlphoto-src). "--provenance content" cannot help here.
        logger.error(
            f"REFUSING {len(refused)} file(s): their output path holds a JPEG/PNG "
            f"this tool did not write (no jxlphoto-src marker — the camera's own "
            f"file, say). Converting would replace it.")
    else:
        logger.error(
            f"REFUSING {len(refused)} file(s): their output already exists and belongs "
            f"to a DIFFERENT source. Converting would overwrite it — and if an earlier "
            f"run deleted that source, the output is the only copy of the photo.")
    for _s, _o, _w in refused[:10]:
        logger.error(f"    {_s}")
        logger.error(f"      -> {_o} ({_w})")
    if len(refused) > 10:
        logger.error(f"    ... and {len(refused) - 10} more")
    logger.error(
        "  These were NOT converted and NOTHING was deleted. Rename them or write "
        "into another folder." +
        ("" if (decode_lossless or PROVENANCE_CHECK == "content" or _only_originals)
         else " If you MOVED the sources, re-run with --provenance content."))
    if _marker_refusal:
        for _l in _guard_refusal_hint(False):
            logger.error(_l)
    return kept, refused + at_once


def _provenance_filter(pairs, mode, decode_lossless=False,
                       output_arg=None, source_root=None, would_write=None,
                       dry_run=False, explicit_overwrite=False, lossless_route=False,
                       workers=1):
    """Drop pairs whose output already exists and came from a DIFFERENT source.

    The STRICT check (every existing output must prove it came from this
    source) runs in the folder-collapsing modes with DELETE_SOURCE armed.
    Every other run gets _foreign_overwrite_filter: only the outputs it is
    about to overwrite (would_write), refused only on positive evidence that
    they are another source's.

    decode_lossless: the JXL -> JPEG recovery path, whose output must stay
    byte-identical and therefore carries no marker. checksums.md5 holds the
    ORIGINAL JPEG's hash keyed by the JXL, so an existing output matching it
    came from this source — that is a stronger proof than any marker.

    Returns (kept_pairs, refused) — refused is [(src, out, why)].

    Round 127 fix pass 6 (m2 of fix-check 5): first of all, an output this
    run would write over that its folder's ledger records as an original
    this toolkit sent there is refused, with --overwrite and --force-convert
    too (_sent_original_refusals). Round 130: then the pairs whose output
    holds another photo of the same name leave, counted on their own
    (_refuse_another_photo).
    """
    pairs, sent_refused = _sent_original_refusals(pairs, would_write)
    pairs = _refuse_another_photo(
        pairs, would_write, lossless_route or decode_lossless, workers,
        strict=DELETE_SOURCE and _run_collapses_structure(mode, output_arg, source_root))
    kept, refused = _provenance_filter_inner(
        pairs, mode, decode_lossless, output_arg, source_root, would_write, dry_run,
        explicit_overwrite, lossless_route, workers)
    gone = {os.path.normcase(str(o)) for _s, o, _w in refused}
    _common._only_planned(_OVER_UNASKED, [k for k in _OVER_UNASKED if k not in gone])
    return kept, sent_refused + refused


def _refuse_another_photo(pairs, would_write, lossless, workers, strict=False):
    """Round 130 (#1129): an existing output of ANOTHER photo is neither "up
    to date" nor written over (_common._find_other_photos: the rules), dry run
    or not. A JPEG or PNG over a JXL: all of them; the pictures are not
    compared on the lossless route, where the checksum guard refuses any other
    JPEG already. A JXL's JPEG or PNG follows its master: only "up to date" is
    judged, but in a run that deletes the JXL (a 16-bit PNG) it is no copy any
    more, and is asked like the others (#1139). Returns the pairs left; the
    others are in _OTHER_PHOTOS."""
    cases, new_in = [], set()
    for src, out in pairs:
        state = _path_state(out)
        if state == _PATH_ABSENT:
            new_in.add(src.parent)
        if state == _PATH_PRESENT:
            try:
                skip = would_write is not None and not would_write(src, out)
            except OSError:
                skip = False
            cases.append(_common._OutputCase(str(src), src, out, skip, None))
    if not cases:
        return pairs
    encode = [c for c in cases if c.out.suffix.lower() == ".jxl"]
    decode = [c for c in cases if c.out.suffix.lower() != ".jxl"]

    def my_pixels(c):
        # As djxl returns the JXL: upright.
        return _orient_upright(_image_pixels(c.src), _jxl_orientation(c.out) or 1)

    def twin(c, s):
        # .jpeg for .jpg is a renamed file, never another kind.
        jpeg = c.src.suffix.lower() in JPEG_EXTS
        e = _common._record_names_twin(
            s.srcs, c.src, (".tif", ".tiff") + ((".png",) if jpeg else (".jpg", ".jpeg")))
        if e:
            return f"its record says it was made from {c.src.with_suffix(e).name}"
        # A JPEG archive carries no record: asked only then.
        return ("it is a lossless JPEG archive (jbrd): it holds a JPEG, not this PNG"
                if not jpeg and not s.srcs and _jbrd_box_state(c.out) else None)

    def own_export(c):
        # Any mark of this toolkit (a resized or sRGB copy has no jxlphoto-src).
        # XMP that cannot be read is no verdict.
        return _made_here(c.src)

    def made_of(jxl, photo):
        # The JXL's own word: its record or, for a packed JPEG, its line in checksums.md5.
        # That line speaks of a name: another JXL can lie there since, so it counts only
        # for the very JXL it was written for.
        with contextlib.suppress(OSError):
            if _file_content_id(photo) in _common._jxl_says(jxl).sums:
                return True
            stored = read_md5_db(jxl)
            return (stored is not None and bool(_jbrd_box_state(jxl))
                    and md5_of_file(photo) == stored
                    and _jxl_binds_to_archived_jpeg(jxl, photo, stored))
        return False

    lines = {}

    def packed(jxl):
        """_settle_skips' question: "line", "none", or "" (no packed JPEG)."""
        if not _jbrd_box_state(jxl):
            return ""
        folder = jxl.parent
        if folder not in lines:
            try:
                text = (folder / CHECKSUMS_FILENAME).read_text("utf-8-sig", "replace")
            except OSError:
                text = ""
            lines[folder] = {p[1].lstrip("*").strip() for x in text.splitlines()
                             if not x.startswith("#") and len(p := x.split(None, 1)) == 2}
        return "line" if jxl.name in lines[folder] else "none"

    def same(c):
        """Is this the JPEG or PNG its JXL was made from (_common._settle_skips)?"""
        if made_of(c.out, c.src):
            return True
        packed_jpeg = bool(_jbrd_box_state(c.out))
        if not (_common._jxl_says(c.out).sums or packed_jpeg):
            return None
        if not packed_jpeg and _jxl_says_lossless(c.out) is not False:
            return proof(c) is None
        with tempfile.TemporaryDirectory(prefix="jxl_verify_", dir=TEMP_DIR) as tmp:
            theirs = _canon_pixels(_decode_in_source_colours(c.out, Path(tmp)))
        return not _common._another_picture(
            _canon_pixels(my_pixels(c)), theirs, derived=_common.DERIVED_MARK_PREFIX.encode(
                "ascii") in (_common._jxl_plain_boxes(c.out, exif=False)[1] or b""))

    def proof(c):
        """Is this JPEG or PNG what its JXL was made from? By its bytes, else by
        its picture (only its metadata was changed). An export of that JXL never
        replaces it: _export_over_master_why refuses it after this, in its own words."""
        if made_of(c.out, c.src):
            return None
        if own_export(c) and _export_over_master_why(c.src, c.out, _read_source_markers_batch(
                [c.out]).get(str(c.out)) or {}):
            return None
        with tempfile.TemporaryDirectory(prefix="jxl_verify_", dir=TEMP_DIR) as tmp:
            theirs = _canon_pixels(_decode_in_source_colours(c.out, Path(tmp)))
        if _common._same_picture(_canon_pixels(my_pixels(c)), theirs,
                                 not _jbrd_box_state(c.out)
                                 and _jxl_says_lossless(c.out) is not False):
            return None
        return _common._NOT_PROVEN

    # "Free up space" (--set-aside) takes originals away without a run that
    # deletes: the JXL of that name can then be the only copy of the older photo.
    # One that would be written over on the lossless route is the checksum guard's.
    left = _common._aside_left(_G, {str(c.src) for c in encode} | {
        str(c.out) for c in decode if not c.skip and not lossless}, {str(c.out) for c in encode})
    skips = []
    other, _n = _common._find_other_photos(
        _G, encode, lambda c: _common._picture_moments(c.src),
        # (The lossless route never writes over a JXL that is no packed JPEG: no mark there.)
        lambda c: _common._jxl_says(c.out)._replace(**({"only": False} if lossless else {})),
        twin=lambda c, s: None if (why := twin(c, s)) and own_export(c) else why,
        workers=workers, deleting=DELETE_SOURCE,
        scene=None if lossless else lambda c: _common._other_scene_why(
            lambda: my_pixels(c), lambda: _common._jxl_picture(_G, c.out), middle=True),
        left=lambda c, s: "" if lossless and not c.skip else left(c.src, c.skip, s),
        proof=proof, unasked=None if lossless else _OVER_UNASKED, skips=skips)
    # A packed JPEG made again from its own JPEG's pixels: proven, not counted.
    for key in [k for k, v in _OVER_UNASKED.items()
                if _jbrd_box_state(v[1]) and made_of(v[1], v[0])]:
        del _OVER_UNASKED[key]
    # Where this run deletes and drops the folders, its strict guard wants a proof of every
    # output that is there, skipped or not, and names what has none: no probe. Nor where
    # originals are set aside, for their gate asks each one and has words of its own.
    strict = strict or bool(_ASIDE)
    _common._say_skips(_G, _common._settle_skips(
        _G, [] if strict else skips, other, same, lambda c, _said: own_export(c), _SKIPS,
        packed=lambda c: packed(c.out), new_in=new_in, workers=workers), "file(s)", "JXL", "")
    other = _common._say_other_photos(
        _G, other, "NOT ARCHIVED: {n} file(s) whose JXL name is taken by another photo. Both "
        "files of each stay as they are.",
        "Give the file another name, move that JXL to another folder, or choose another "
        "output folder.",
        "The same photo, its time changed in the JPEG or PNG: move that JXL to another folder "
        "and run again. Changed in the JXL: change it in the JPEG or PNG too."
        if lossless else
        f"The same photo, its time changed in the JPEG or PNG: {_common._alone('file')}. Changed "
        "in the JXL: change it in the JPEG or PNG too (--overwrite would put the old time back).")

    def moment_of(c):
        m = _common._jxl_says(c.src).moment
        return [m] if m else []

    def lets_the_jxl_go(c):
        # What _lossy_decode_keep_reason asks of the copy when it is written:
        # only a 16-bit PNG may replace its JXL. A JPEG or an 8-bit PNG
        # follows its master, with --delete-source on the command line too.
        return (DELETE_SOURCE and not lossless and c.out.suffix.lower() in PNG_EXTS
                and _png_output_depth(c.src, LABEL_BITS or PNG_DEFAULT_BIT_DEPTH) == 16)

    def its_copy(c):
        return _common._other_scene_why(
            lambda: _common._jxl_picture(_G, c.src), lambda: _image_pixels(c.out), middle=True)

    def copy_proof(c):
        """Does this JXL hold the photo of that JPEG or PNG? It was made from it, or
        that file is a copy of it, whatever was done to it since: its mark names
        these very bytes (a path would name another roll's JXL too), or the two are
        one picture."""
        if made_of(c.src, c.out):
            return None
        if _image_xmp_mentions(c.out, (SRCSUM_PREFIX + _file_content_id(c.src)).encode("ascii")):
            return None
        with tempfile.TemporaryDirectory(prefix="jxl_verify_", dir=TEMP_DIR) as tmp:
            mine = _canon_pixels(_decode_in_source_colours(c.src, Path(tmp)))
        if _common._same_picture(_canon_pixels(_image_pixels(c.out)), mine,
                                 _jxl_says_lossless(c.src) is not False):
            return None
        return ("that file is not the one this JXL was made from, nor a copy of it, nor the same "
                "picture")

    def same_copy(c):
        """Was that JPEG or PNG made from this JXL, or this JXL from it? A copy was made
        with other settings, perhaps: only another scene makes it another photo's."""
        if made_of(c.src, c.out) or copy_proof(c) is None:
            return True
        why, sure = _common._other_scene_why(
            lambda: _common._jxl_picture(_G, c.src),
            lambda: _orient_upright(_image_pixels(c.out), (
                _jbrd_box_state(c.src) and _jxl_orientation(c.src)) or 1), middle=True)
        return False if why and sure else None

    def silent(c, said):
        # A copy that is resized, sharpened or in other colours has no record by design; the
        # file this JXL was made from has none either.
        return said != "elsewhere" and (
            _made_here(c.out)
            or _common._record_names_path(_common._jxl_says(c.src).srcs, c.out))

    copies, groups, skips = {}, {True: [], False: []}, []
    for c in decode:
        groups[lets_the_jxl_go(c)].append(c)
    for going, group in groups.items():
        copies.update(_common._find_other_photos(
            _G, group, moment_of,
            lambda c: _common._image_says(c.out)._replace(srcs=_src_ids_of(c.out)),
            workers=workers, deleting=going, scene=its_copy if going else None,
            left=lambda c, s: "" if lossless or c.skip else left(c.out, False, s),
            proof=copy_proof, skips=skips)[0])
    _common._say_skips(_G, _common._settle_skips(
        _G, [] if strict else skips, copies, same_copy, silent, _SKIPS, packed=lambda c: packed(c.src),
        new_in=new_in, workers=workers), "JXL(s)", "JPEG or PNG", "")
    copies = _common._say_other_photos(
        _G, copies, "NOT CONVERTED: {n} JXL(s) whose JPEG or PNG is another photo's. Both files "
        "of each stay as they are.",
        "Give one of the two another name, move that JPEG or PNG to another folder, or choose "
        "another output folder.",
        f"The same photo: a copy follows its master. To make it again with the JXL's time, "
        f"{_common._alone('JXL')}.")
    other.update(copies)
    _OTHER_PHOTOS.update(other)
    return [p for p in pairs if str(p[0]) not in other]


def _sent_original_refusals(pairs, would_write):
    """(pairs left, refused): the pairs whose existing output is an original
    this toolkit sent there (_sent_original_words) and that this run would
    write over (would_write; a question that fails counts as yes) are
    refused, each said at WARNING. Never written over: once its photo is
    gone it may be the only copy of that version."""
    kept, refused, ledgers = [], [], {}
    for src, out in pairs:
        why = _sent_original_words(out, ledgers)
        if why:
            try:
                writes = would_write is None or would_write(src, out)
            except OSError:
                writes = True
            if writes:
                logger.warning(f"  REFUSED | {src.name} -> {out} | {why}")
                refused.append((src, out, why))
                continue
        kept.append((src, out))
    return kept, refused


def _provenance_filter_inner(pairs, mode, decode_lossless, output_arg, source_root,
                             would_write, dry_run, explicit_overwrite, lossless_route,
                             workers=1):
    """_provenance_filter's checks of provenance (its docstring)."""
    if not (DELETE_SOURCE and _run_collapses_structure(mode, output_arg, source_root)):
        return _foreign_overwrite_filter(pairs, decode_lossless, would_write, dry_run,
                                         explicit_overwrite, lossless_route, workers)
    existing = sorted({out for _s, out in pairs if _path_state(out) != _PATH_ABSENT})
    if not existing:
        return pairs, []
    logger.info(f"Provenance: checking {len(existing)} existing output(s) "
                f"(--provenance {PROVENANCE_CHECK})...")
    marks = {} if decode_lossless else _read_source_markers_batch(existing)
    kept, refused = [], []
    for src, out in pairs:
        if _path_state(out) == _PATH_ABSENT:
            kept.append((src, out))
            continue
        if decode_lossless:
            stored = read_md5_db(src)
            _out_md5 = None
            if stored is not None:
                try:
                    _out_md5 = md5_of_file(out)
                except OSError as e:
                    refused.append((src, out, f"could not hash the existing output ({e})"))
                    continue
            if stored is not None and stored == _out_md5:
                # The JPEG matches the stored hash — but that hash is keyed by
                # the JXL's NAME. A swapped same-named JXL passes that check,
                # so bind it to the JXL's CONTENT before trusting the pair.
                if _jxl_binds_to_archived_jpeg(src, out, stored):
                    kept.append((src, out))
                    continue
                why = ("this JXL is not the file the existing JPEG was "
                       "recovered from (swapped or replaced same-named JXL)")
            else:
                why = ("no checksum to prove it" if stored is None
                       else "the existing JPEG is not the one this JXL holds")
        else:
            # A jbrd-carrying JXL gets NO XMP markers (they would break
            # djxl --reconstruct_jpeg), so marker provenance can never match.
            # Its provenance is the checksums.md5 db instead — same idea as
            # decode_lossless, but keyed by the OUTPUT's name: the db holds
            # the SOURCE JPEG's hash under the JXL's name. The content-binding
            # check additionally proves the JXL on disk is the file that
            # archived this source, not a swapped same-named replacement.
            _out_jb = _jbrd_box_state(out) if out.suffix.lower() == ".jxl" else False
            if _out_jb is None:
                why = ("it could not be read to tell whether it is a lossless JPEG "
                       "archive (jbrd) — locked by another program, or gone? Run again")
            elif _out_jb:
                stored = read_md5_db(out)
                if stored is None and _adopt_reconstructed_archive(src, out, dry_run):
                    kept.append((src, out))       # #556: proven by reconstruction
                    continue
                if stored is None:
                    if dry_run:
                        why = ("no checksum to prove it (a real run checks whether "
                               "djxl --reconstruct_jpeg gives this JPEG back from it)")
                    elif not STORE_MD5:
                        why = "no checksum to prove it (--no-md5 records none)"
                    elif not _tool_at_least("djxl", 0, 12):
                        why = ("no checksum to prove it, and djxl < 0.12 cannot check "
                               "it by reconstruction")
                    else:
                        why = ("no checksum to prove it, and djxl --reconstruct_jpeg "
                               "does not give this JPEG back from it")
                else:
                    try:
                        _src_md5 = md5_of_file(src)
                    except OSError as e:
                        refused.append((src, out, f"could not hash the source ({e})"))
                        continue
                    if stored != _src_md5:
                        why = "the stored checksum does not match this source"
                    elif _jxl_binds_to_archived_jpeg(out, src, stored):
                        kept.append((src, out))
                        continue
                    else:
                        why = ("this JXL is not the file the checksum was recorded "
                               "for (swapped or replaced same-named JXL)")
            else:
                info = marks.get(str(out)) or {"src": None, "srcsum": None}
                if _provenance_ok(info, src, PROVENANCE_CHECK):
                    # #1113: its own JXL, but the source may be an export that
                    # came back to the original's name.
                    why = (_export_over_master_why(src, out, info)
                           if out.suffix.lower() == ".jxl" and src.suffix.lower() not in JXL_EXTS
                           and (would_write is None or would_write(src, out)) else None)
                    if not why:
                        kept.append((src, out))
                        continue
                elif info.get("unread"):
                    why = ("its provenance markers could not be read (the exiftool "
                           "batch failed or stalled, or its XMP could not be parsed) — re-run once exiftool reads "
                           "the folder again")
                else:
                    why = ("no provenance marker (written by an older version, or "
                           "not by this tool — an original JPEG/PNG?)"
                           if not (info.get("src") or info.get("srcsum"))
                           else "it was made from a different source")
        refused.append((src, out, _damaged_output_why(out) or why))
    if refused:
        logger.error(
            f"REFUSING {len(refused)} file(s): their output already exists and did "
            f"not come from them. Converting would overwrite someone else's output, "
            f"and --delete-source would then destroy what it held.")
        for _s, _o, _w in refused[:10]:
            logger.error(f"    {_s}")
            logger.error(f"      -> {_o} ({_w})")
        if len(refused) > 10:
            logger.error(f"    ... and {len(refused) - 10} more")
        logger.error(
            "  These were NOT converted and NOTHING was deleted. Rename them, pick a "
            "mode that keeps folder structure (0/1/3/8), or drop --delete-source." +
            ("" if (decode_lossless or PROVENANCE_CHECK == "content") else
             " If you MOVED the sources, re-run with --provenance content."))
        logger.error(f"  Details: {GUARD_DOC_URL}")
    return kept, refused


def _lossy_skip_marks(results, src_map) -> dict:
    """Markers of every pre-existing output a lossy --delete-skipped could
    delete a source for, in one batch (T1 of the 2026-10-08 audit)."""
    if not DELETE_SKIPPED:
        return {}
    finals = []
    for result in results:
        if result[1] == "skipped":
            _sm = src_map.get(result[0])
            if _sm is not None and _sm[1] is not None:
                finals.append(_sm[1])
    return _read_source_markers_batch(finals) if finals else {}


def _lossy_skip_unproven(src_path, final_file, marks) -> bool:
    """True when an already-existing LOSSY output cannot prove it was made
    from `src_path` as it is now: its provenance marker is absent, unreadable
    or names another file, or the source's bytes no longer match the recorded
    srcsum. A jbrd JPEG archive is proven by the reconstruction test
    instead, so it is never judged here. Before this, a same-named JPEG from
    anywhere (the camera's own, next to the archived master) deleted the
    master JXL — reproduced in the 2026-10-08 audit."""
    if (final_file.suffix.lower() == '.jxl'
            and src_path.suffix.lower() in JPEG_EXTS):
        _jb = _jbrd_box_state(final_file)
        if _jb is None:
            return True             # cannot tell what it is: never a proof
        if _jb:
            return False
    info = marks.get(str(final_file)) or {"src": None, "srcsum": None}
    # The path alone is the overwrite guard's question; deleting the source
    # also needs its CURRENT bytes to match the recorded srcsum — a source
    # replaced in place since that output was written is SKIPPED here (the
    # output exists), and the stale output deleted the only copy of it.
    return not _provenance_proves_archive(info, src_path, PROVENANCE_CHECK)


# #619: the delete gates' line for a source that is gone before its turn
# (another run or program deleted or moved it) — nothing to delete.
_SOURCE_GONE = ("SKIP (the source no longer exists — deleted or moved by another "
                "run or program while this one ran; nothing to delete)")

_LOSSY_SKIP_KEEP = ("KEEP (the existing output carries no provenance marker "
                    "MATCHING this source as it is now — absent, foreign, or the "
                    "source changed since that output was written — so it cannot "
                    "prove it is this file's conversion)")


def _plan_would_delete_source(pairs, smart_mode, reconvert_explicit) -> bool:
    """Would this plan even ATTEMPT a source deletion? The gates only delete
    for real conversions — or, under --delete-skipped, for the already-
    archived ones.

    The old confirmation ran before the plan was known: a no-TTY re-run of an
    already-archived folder (--delete-source, no --delete-skipped) was asked
    for a token it could not answer, exited 3, and would exit 3 FOREVER — with
    not a single deletion pending. Fail closed: any doubt (a file that would
    be processed, or a deletion-eligible skip) keeps the prompt.
    """
    for src, out in pairs:
        if should_process(src, out, smart_mode, reconvert_explicit):
            return True
        if DELETE_SKIPPED and _path_state(out) != _PATH_ABSENT:
            return True
    return False


def _delete_extras() -> dict:
    """Deletion counts for the run summary, so the wrapper's manifest recap can
    report the most destructive thing the tool does instead of staying silent.

    Empty without --delete-source: nothing was delete-eligible, and a nonzero
    "kept" from a staging anomaly would have read as a gate holding something
    back on a run that could not delete anything."""
    if not DELETE_SOURCE:
        return {}
    return {
        _common.SUMMARY_DELETED: _delete_stats["deleted"],
        _common.SUMMARY_DELETED_ARCHIVED: _delete_stats["deleted_archived"],
        _common.SUMMARY_KEPT: _delete_stats["kept"],
    }


def _log_delete_summary() -> None:
    if not DELETE_SOURCE:
        return
    logger.info(f"Sources DELETED: {_delete_stats['deleted']}"
                + (f" ({_delete_stats['deleted_archived']} already archived)"
                   if _delete_stats["deleted_archived"] else "")
                + f" | kept by a gate: {_delete_stats['kept']}")


def _apply_staging_args(args) -> None:
    """Resolve the effective staging directory and sweep it when asked.

    Two rules all three cmd_* entry points share, which is why they live here
    rather than being repeated (and drifting) three times:

      * `--staging` OVERRIDES the TEMP2_DIR script setting; its ABSENCE must not
        erase it. The old unconditional `TEMP2_DIR = args.staging` made the
        documented setting dead code (README: "Set TEMP2_DIR to SSD when source
        is on HDD").
      * `--clean-staging` sweeps the EFFECTIVE directory, and never on a dry
        run: the leftovers it deletes are the failed outputs the KEEP path
        deliberately preserved, and a simulation must not touch the disk.

    Call AFTER setup_logger(): on the module-level logger these messages have no
    handler, so the INFO lines vanish and the warnings land on raw stderr.
    """
    global TEMP2_DIR
    if args.staging is not None:
        TEMP2_DIR = args.staging
    if not getattr(args, "clean_staging", False):
        return
    if TEMP2_DIR is None:
        logger.warning("--clean-staging: no staging directory configured; nothing to clean")
    elif getattr(args, "dry_run", False):
        logger.info("--clean-staging: skipped (dry run); re-run without --dry-run to sweep")
    else:
        _clean_staging(TEMP2_DIR)


# --------------------------------------------─
# PLANNING: which files a run takes, and where each output goes
# --------------------------------------------─
# One answer for the three commands (cmd_transcode, cmd_convert, cmd_auto's
# groups) and for the wrapper's file count and collision scan, which import
# this module and ask instead of copying these rules (refactor C1).

def _route(cmd, auto_decode, args):
    """main()'s routing of a determine_command answer: ("transcode", decode),
    ("convert", from_jxl) or ("auto", None). An auto run with --decode is the
    lossless recovery (cmd_transcode). main() and _planned_sources route
    through here."""
    if cmd == "transcode":
        return "transcode", bool(args.decode or auto_decode)
    if cmd == "convert":
        return "convert", bool(args.input.suffix.lower() == '.jxl' or args.decode)
    if cmd == "auto":
        if args.decode:
            return "transcode", True
        return "auto", None
    return cmd, None


def _lossless_route(src: Path, args):
    """main()'s routing for one source: True on the bit-exact route, False
    on the convert route, None for a JXL of an auto run (its jbrd box
    decides: cmd_auto)."""
    cmd, auto_decode, _why = determine_command(args.input, args.force_transcode,
                                               args.force_convert)
    route, _flag = _route(cmd, auto_decode, args)
    if route == "transcode":
        return True
    if route != "auto":
        return False
    ext = src.suffix.lower()
    if ext in JPEG_EXTS:
        return True
    if ext in JXL_EXTS:
        return None
    return False


def _convert_ext(args) -> str:
    """The extension of a JXL decoded on the convert route: png for --format
    png and for a 16-bit JPEG request (JPEG has no 16-bit), jpg otherwise —
    the rule cmd_convert and _process_file_group apply before their pairs."""
    fmt = args.format or "jpeg"
    if fmt in ("jpeg", "jpg"):
        return "png" if args.bit_depth == 16 else "jpg"
    return "png"


def _derivative_requested(args) -> bool:
    """_is_derivative() read from the command line: resize or sharpening
    asked for. main() sets the globals _is_derivative() reads from these
    flags (_configure_run); the wrapper asks _planned_output without running
    main(), so the plan reads the flags themselves (#663)."""
    return bool(getattr(args, "resize_long", None) is not None
                or getattr(args, "resize_short", None) is not None
                or getattr(args, "resize_percent", None) is not None
                or (getattr(args, "sharpen", None) or "none") != "none")


def _auto_jxl_output(src: Path, args, single_file: bool):
    """Where an auto run writes a JXL: the convert route's place for a
    derivative (resize/sharpening decode and re-encode every JXL, a jbrd
    archive too: cmd_auto, #663; a colour conversion too since rc7, A3), else
    the place both routes agree on, else the route its jbrd box picks — the
    box is read only when the two routes would write different paths (a
    rename, a PNG)."""
    on_convert = _output_on_route(src, args, False, single_file)
    if _derivative_requested(args) or bool(getattr(args, "icc_profile", None)
                                            or getattr(args, "to_srgb", False)):
        return on_convert
    on_transcode = _output_on_route(src, args, True, single_file)
    if str(on_transcode) == str(on_convert):
        return on_transcode
    return on_transcode if has_jbrd_box(src) else on_convert


def _planned_output(src: Path, args, lossless: Optional[bool] = None):
    """Where a run with these arguments writes src's output, or None when
    modes 6/7 leave src out (outside the export marker or the mode-7
    subfolder). One answer for cmd_transcode, cmd_convert, cmd_auto's groups
    and the wrapper's collision scan (refactor C1).

    lossless: True on the bit-exact route (a JPEG -> JXL transcode, a JXL
    recovered as its JPEG: the original name, never renamed), False on the
    convert route (a re-encode: --rename-from applies) — what each cmd_*
    already knows. None, for a caller that does not (the wrapper): decided
    like main() routes the run (_lossless_route). A JXL of an auto run is
    the one source its jbrd box decides (_auto_jxl_output). The resolvers'
    warnings are then logged twice: only the wrapper, whose logger copy is
    silent, passes None.

    Needs args.input, args.output, args.mode, args.force_transcode,
    args.force_convert, args.decode, args.format, args.bit_depth,
    args.output_name, args.output_suffix, args.rename_from, args.rename_to
    and the resize/sharpen flags; the marker and folder settings are this
    module's globals."""
    single_file = args.input.is_file()
    if lossless is None:
        lossless = _lossless_route(src, args)
        if lossless is None:
            return _auto_jxl_output(src, args, single_file)
    return _output_on_route(src, args, lossless, single_file)


def _output_on_route(src: Path, args, lossless: bool, single_file: bool):
    """_planned_output on a known route (lossless: the bit-exact one), with
    single_file (the input is a file) known: a planning loop asks it once,
    not once per source (#665)."""
    _input_root = args.input.parent if single_file else args.input
    # Modes 6/7 anchor the export marker at or below the INPUT (#601, as the
    # encoder and the recompressor do), never at the output folder: given an
    # output positional, a 'Lightroom_Export' above the library anchored there
    # and the output landed in Lightroom_Export/<folder>/<the library's path>.
    output_root = (_input_root if args.mode in (6, 7)
                   else args.output or _input_root)
    kept_root = (_common._kept_root(src, args, single_file)
                 if args.mode == 2 and args.output else None)
    if kept_root:
        output_root = kept_root
    if lossless:
        return resolve_output_transcode(src, args.mode, output_root,
                                        src.suffix.lower() not in JPEG_EXTS,
                                        single_file=single_file)
    decode = src.suffix.lower() in JXL_EXTS
    # Mode 2: an explicit output dir -> flat into it. Otherwise: opt-in
    # --output-suffix -> <folder><suffix>/ sibling folders; default -> flat
    # into the input root (same layout as the transcode path). For a FILE
    # input the "root" is its parent folder.
    _suffix = args.output_suffix if args.output_suffix is not None else (CONVERT_OUTPUT_SUFFIX or None)
    resolve_root = (kept_root or (None if _suffix else _input_root)) if args.mode == 2 else output_root
    _eff_suffix = args.output_suffix if args.output_suffix is not None else (CONVERT_OUTPUT_SUFFIX or "")
    return resolve_output_convert(src, args.mode, _convert_folder_name(args), _eff_suffix,
                                  _convert_ext(args) if decode else "jxl",
                                  args.rename_from, args.rename_to,
                                  resolve_root, decode=decode,
                                  single_file=single_file)


def _planned_groups(args, read=True):
    """main()'s routing (determine_command, _route) and the finders its
    command uses (_transcode_sources, _convert_sources, _auto_sources —
    without the walks that only feed a log line): (route, [(files,
    lossless)]), lossless being the route of the group's files (True: the
    bit-exact one; None: the JXLs of an auto run, which their jbrd box
    decides). A FILE in modes 6/7 takes nothing: the run refuses it (exit 2,
    _configure_run; #667)."""
    if args.mode in (6, 7) and args.input.is_file():
        return None, []
    cmd, auto_decode, _why = determine_command(args.input, args.force_transcode,
                                               args.force_convert)
    route, flag = _route(cmd, auto_decode, args)
    if route == "transcode":
        files, _root = _transcode_sources(args, flag, read=read)
        return route, [(files, True)]
    if route == "convert":
        files, _root, _direction = _convert_sources(
            args, "from_jxl" if flag else "to_jxl", announce=False, read=read)
        return route, [(files, False)]
    if route == "auto":
        jpeg_files, png_files, jxl_files = _auto_sources(args, announce=False, read=read)
        return route, [(jpeg_files, True), (png_files, False), (jxl_files, None)]
    return route, []


def _planned_sources(args, read_markers=True) -> list:
    """The files a run with these arguments takes (_planned_groups), after
    the modes 6/7 filter: what the wrapper's file count asks, instead of
    copying this script's rules (refactor C1). Only modes 6/7 leave a file
    out, so only there is each file's place resolved (#665) — a JXL of an
    auto run on the convert route, without reading its jbrd box: both routes
    leave out the same files. read_markers=False keeps the derivatives a
    decode leaves out in modes 6/7 (#602) without reading every JXL's
    markers; the thumbnail pages a resized/colour-converted run skips (#555)
    are never left out here. Needs the arguments _planned_output reads."""
    route, groups = _planned_groups(args, read=read_markers)
    if args.mode not in (6, 7):
        return [f for files, _lossless in groups for f in files]
    single_file = args.input.is_file()
    pairs = []
    for files, lossless in groups:
        for f in files:
            out = _output_on_route(f, args, bool(lossless), single_file)
            if out is not None:
                pairs.append((f, out))
    # The transcode route's JPEG archiving leaves out JPEG exports too (rc7,
    # A4); its JXL recovery never left out derivatives.
    if read_markers and not single_file and (
            route != "transcode" or not any(s.suffix.lower() in JXL_EXTS for s, _o in pairs)):
        pairs = _drop_derivative_pairs(pairs, args.mode,
                                       overwrite=bool(getattr(args, "overwrite", False)))
    return [f for f, _o in pairs]


def _planned_pairs(args, read_markers=True) -> list:
    """(source, output) for each file a run with these arguments takes: the
    files of _planned_groups, each output resolved once, on its file's route
    (an auto run's JXL: _auto_jxl_output), the files modes 6/7 leave out
    dropped. What the wrapper's collision scan asks (refactor C1): one walk
    and one resolution per file, where asking _planned_sources and then
    _planned_output walked the tree's outputs two or three times (#665).
    read_markers as in _planned_sources."""
    route, groups = _planned_groups(args, read=read_markers)
    single_file = args.input.is_file()
    pairs = []
    for files, lossless in groups:
        for f in files:
            out = (_auto_jxl_output(f, args, single_file) if lossless is None
                   else _output_on_route(f, args, lossless, single_file))
            if lossless is None and out is not None:
                out = _auto_twin_output(f, out, args, read_markers)
            if out is not None:
                pairs.append((f, out))
    # The transcode route's JPEG archiving leaves out JPEG exports too (rc7,
    # A4); its JXL recovery never left out derivatives.
    if read_markers and not single_file and (
            route != "transcode" or not any(s.suffix.lower() in JXL_EXTS for s, _o in pairs)):
        pairs = _drop_derivative_pairs(pairs, args.mode,
                                       overwrite=bool(getattr(args, "overwrite", False)))
    return pairs


def _auto_twin_output(src: Path, out, args, read_markers: bool):
    """An auto run's JPEG archive whose recovered JPEG is already there under
    another JPEG extension (foto.jpeg; the decode's name is foto.jpg): the run
    names its output after that file (A-051, cmd_auto's _AUTO_OUTPUT_OVERRIDE),
    so the plan does too (R4 review, S2: the wizard's count showed a file to
    write that the run skips). Only on the bit-exact route — a derivative run
    re-encodes every archive — and only for a JXL with a jbrd box. The run
    proves the pair by content (_archive_of); read_markers=False (the
    wizard's count and collision walk, which read no marker, #652) takes the
    twin by its name and the box alone (_jbrd_box_state: a box that cannot be
    read keeps the decode's own name)."""
    if _derivative_requested(args) or getattr(args, "icc_profile", None) \
            or getattr(args, "to_srgb", False):
        return out
    twin = _existing_jpeg_twin(out)
    # A box that cannot be read is "cannot tell": the plan keeps the name the
    # decode would give (the run makes such a file an error, A-042).
    if twin is None or _jbrd_box_state(src) is not True:
        return out
    if read_markers and not _archive_of(src, twin):
        return out
    return twin


def _transcode_sources(args, decode, read=True):
    """The files a lossless transcode run takes (JXLs to decode, else JPEGs;
    flat in modes 0/1) and its output root: moved out of cmd_transcode
    unchanged, so _planned_sources asks the same finders (refactor C1)."""
    _common._links_begin(_G, args)
    if args.input.is_file():
        files = [args.input]
        output_root = args.output or args.input.parent
    elif decode:
        files = find_jxls_flat(args.input) if args.mode in (0, 1) else find_jxls_recursive(args.input)
        output_root = args.output or args.input
    else:
        files = find_jpegs_flat(args.input) if args.mode in (0, 1) else find_jpegs_recursive(args.input, args)
        output_root = args.output or args.input
    files, = _without_links(args, [files], JXL_EXTS if decode else JPEG_EXTS)
    if not decode:
        # Round 127: an original sent earlier into its JXL's folder, still the
        # same bytes as its JPEG, is not a photo of its own.
        files = _drop_sent_originals(files, lambda f: _planned_output(f, args, lossless=True),
                                     read=read, single=args.input.is_file())
    return files, output_root


def cmd_transcode(args, auto_decode: bool = False):
    """Returns (errors, cancelled): error count and whether the user declined
    the delete confirmation."""
    global _counter, STORE_MD5, DELETE_SOURCE
    _counter = {"done": 0, "total": 0}
    _planned_outputs.clear()        # run-scoped (#615)
    _planned_source_ids.clear()     # run-scoped (A-017)

    # Extract reconvert settings
    smart_mode = args.sync
    reconvert_explicit = args.overwrite
    if args.no_md5:
        STORE_MD5 = False
    if args.delete_source:
        DELETE_SOURCE = True

    # Determine direction
    decode = args.decode or auto_decode

    log_file = setup_logger()
    _mend_cut_exports(args, not decode, args.dry_run)
    if not decode:                    # round 127 (m6 a: a decode sends nothing)
        _common._log_sending(_G)
    _warn_if_temp_path_long()               # R8b: only a warning
    _apply_staging_args(args)
    if not args.dry_run and not decode:
        _warn_if_version_unknown("cjxl")     # #694: only a run that encodes

    # A stale staging checksums.md5 from a crashed previous run would leak
    # wrong entries into this run's destination folders — start clean. Skipped
    # on a dry run for the same reason as the sweep above: it is a deletion.
    if TEMP2_DIR is not None and not args.dry_run:
        try:
            (Path(TEMP2_DIR) / CHECKSUMS_FILENAME).unlink(missing_ok=True)
        except OSError:
            pass

    op_type = "TRANSCODE lossless" if not decode else "TRANSCODE decode (lossless recovery)"
    # Determine mode string
    if smart_mode:
        mode_str = "smart (source newer -> reconvert)"
    elif reconvert_explicit:
        mode_str = "reconvert=ON"
    else:
        mode_str = "reconvert=OFF (skip existing)"
    logger.info(f"{op_type} | Mode: {args.mode} | Effort: {args.effort} | "
                f"Store MD5: {STORE_MD5} | delete_source={DELETE_SOURCE} | "
                f"{mode_str} | Staging: {TEMP2_DIR or 'disabled'} | Workers: {args.workers}")
    logger.info(f"Input: {args.input}")
    if not OVERWRITE_GUARD:
        logger.warning("Overwrite guard OFF: an existing output made from another "
                       "source path is overwritten (and logged) instead of refused.")

    # resolve_output_transcode has no rename parameters: only the lossy
    # convert path applies --rename-from/--rename-to. Accepting the flags
    # here without a word looked like a rename had been honored
    # (2026-09-21 audit, item 24).
    if getattr(args, "rename_from", "") or getattr(args, "rename_to", ""):
        logger.warning("--rename-from/--rename-to are ignored for JPEG->JXL "
                       "transcode paths (only the lossy convert path applies them)")

    # Collect files
    files, output_root = _transcode_sources(args, decode)

    if not files:
        logger.warning("No input files found.")
        # An empty run still owes the wrapper a summary: without one the
        # manifest recap prints "(no summary - ok)" in red, whose documented
        # meaning is "the child crashed, was killed, or never launched".
        record_summary(ok=0, overwritten=0, skipped=0, errors=0,
                       log_file=log_file, dry_run=args.dry_run)
        return (0, False)

    logger.info(f"Files found: {len(files)}")

    # Build pairs
    pairs = []
    for f in files:
        out = _planned_output(f, args, lossless=True)
        if out is None:
            continue  # Skip files outside _EXPORT for modes 6/7
        pairs.append((f, out))
    # A JPEG export made from a master (jxlphoto-derived) is not archived
    # (rc7, A4; the decode direction's #602 rule, mirrored).
    if not decode and not args.input.is_file():
        pairs = _drop_derivative_pairs(pairs, args.mode,
                                       overwrite=bool(getattr(args, "overwrite", False)))

    # Progress total must reflect modes 6/7 filtering, not the raw scan
    _counter["total"] = len(pairs)
    if len(pairs) != len(files):
        logger.info(f"Planned: {len(pairs)} (filtered by mode)")

    _abort_on_duplicate_outputs(pairs)
    if not args.dry_run:
        _sweep_orphan_temps(dst for _, dst in pairs)
        _record_planned_outputs(pairs)
        _record_source_ids_at_planning(pairs)
    pairs, _refused = _provenance_filter(
        pairs, args.mode, decode_lossless=decode,
        output_arg=args.output, source_root=_prov_src_root(args),
        would_write=lambda s, o: should_process(s, o, smart_mode, reconvert_explicit),
        dry_run=args.dry_run, lossless_route=not decode, workers=args.workers)
    if _refused or _OTHER_PHOTOS:
        _counter["total"] = len(pairs)

    if args.dry_run:
        # An output that already exists means the real run reports SKIP, not a
        # conversion (should_process is the same predicate the workers use).
        # Counting them as conversions made the dry run an upper bound the run
        # never reaches, and the wrapper sums these toplines (#409 family).
        _dry_pairs = [(f, out, should_process(f, out, smart_mode, reconvert_explicit))
                      for f, out in pairs]
        _same = _dry_same_jpegs(_dry_pairs, args.workers, not args.no_verify) if decode else set()
        _dry_pairs = [(f, out, _go and out not in _same) for f, out, _go in _dry_pairs]
        _n_skip = sum(1 for _f, _o, _go in _dry_pairs if not _go)
        for f, out, _go in _dry_pairs:
            if not _go:
                _lbl = ("SKIP (up to date: the same JPEG is there, byte for byte)" if out in _same
                        else "SKIP (up to date)" if smart_mode else "SKIP (exists)")
                logger.info(f" DRY | {_lbl} | {f.name}")
            else:
                logger.info(f" DRY | {f.name} -> {out}{_dry_new_export(out)}")
        logger.info(f"Dry run: {len(pairs) - _n_skip} files would be processed"
                    + (f"; {_n_skip} would be skipped (output already exists)."
                       if _n_skip else "."))
        _replaced = _dry_run_replaced(o for _f, o, _go in _dry_pairs if _go)
        # A dry run of a DELETE run must say so: the flag that destroys
        # originals was the one thing the simulation never mentioned (bug #267
        # — the preview below only existed in _process_file_group, i.e. cmd_auto).
        if DELETE_SOURCE:
            logger.warning(
                f"Dry run: --delete-source is ARMED. Up to {len(pairs) - _n_skip + len(_same)} "
                f"source file(s) would be DELETED, each only after its output is "
                f"written and passes the integrity check.")
        # Returning without this left emit_summary_json printing the UNTOUCHED
        # default (dry_run=false, ok=0, log=""), so the wrapper's recap showed a
        # simulation as a finished real run with zeros and never printed its
        # [DRY RUN] banner. The encoder and decoder report the planned count.
        if _refused:
            logger.warning(f"Dry run: {len(_refused)} pair(s) would be REFUSED by "
                           f"the provenance check (see above); the real run fails "
                           f"those files.")
        _dry_run_list(_dry_pairs, _refused)          # round 126 (B1)
        record_summary(ok=len(pairs) - _n_skip, overwritten=_replaced, skipped=_n_skip,
                       errors=len(_refused),
                       log_file=log_file, dry_run=True)
        return (0, False)

    # Create the mode-2 output dir only for real runs (dry-run must not write)
    if args.mode == 2 and not args.input.is_file():
        output_root.mkdir(parents=True, exist_ok=True)

    # Group by output folder
    groups = {}
    for f, out in pairs:
        groups.setdefault(out.parent, []).append((f, out))

    # Charged for EVERY mode: deletion is a separate opt-in from the layout,
    # but only when the plan would even attempt a deletion (a re-run of an
    # already-archived folder with no TTY used to be asked a token it could
    # not answer and exited 3 forever — see _plan_would_delete_source).
    if DELETE_SOURCE and _plan_would_delete_source(pairs, smart_mode, reconvert_explicit):
        if DELETE_CONFIRM:
            # Transcode is lossless in both directions (decode requires the jbrd
            # box, checked per file in decode_one_transcode), so the simple
            # 'yes' confirmation applies — the HHMM lossy confirmation is only
            # for lossy converts (cmd_convert/cmd_auto).
            if not confirm_deletion_jpeg():
                logger.info("Deletion not confirmed -- exiting.")
                return (0, True)

    logger.info(f"Output groups: {len(groups)}")

    ok = skipped = overwritten = md5_fail = aborted = 0
    # A refusal is a FAILURE, not a quiet skip: the file was not converted and
    # needs a human, so it must reach the exit code and the wrapper's recap.
    err = len(_refused)
    _source_identity.clear()
    _reset_abort()  # a fresh run must not inherit a previous one's latch
    # Which files actually failed, for the wrapper's end-of-run FAILURES list.
    failed_files = [(str(_s), f"refused: output {_o} already exists and {_w}")
                    for _s, _o, _w in _refused]
    _note_refused(_refused)                 # round 127 fix pass 2 (B1)
    # ONE pool for the whole run: feeding it folder by folder meant a folder
    # with fewer files than --workers could never fill it, and every folder
    # boundary drained it. The staging move is still per-folder and still in
    # bulk (see process_group_transcode).
    results = process_group_transcode(pairs, args.workers, decode,
                                      not args.no_verify, args.mode, reconvert_explicit,
                                      smart_mode, args.effort)

    for result in results:
        status = result[1]
        if status == "ok":
            ok += 1
        # Counted apart from BOTH skipped and errors: the run gave
        # up before these were tried, so they are neither a policy
        # decision nor a failure.
        elif status == "aborted":
            aborted += 1
        elif status == "reconvert":
            ok += 1
            overwritten += 1
        elif status == "skipped":
            skipped += 1
        elif status == "md5_fail":
            err += 1
            md5_fail += 1
            failed_files.append((str(result[0]), "MD5 verification failed"))
        elif status == "error":
            err += 1
            failed_files.append((str(result[0]), str(result[2])))
        else:
            # A status no branch above counts (a new one, forgotten here) is an
            # error, never silence (refactor plan 261113, A4).
            err += 1
            failed_files.append((str(result[0]), f"internal: status {status!r} is not counted"))

    logger.info(f"\n{'-'*50}")
    if decode and md5_fail:
        logger.info(f"Done: {ok} OK | {skipped} skipped | {err} errors ({md5_fail} MD5 failures)")
    else:
        logger.info(f"Done: {ok} OK | {overwritten} reconverted | {skipped} up to date | {err} errors")
    _log_delete_summary()
    logger.info(f"Log: {log_file}")
    if _aborted():
        logger.error(f"RUN ABORTED: {_aborted()}")
        logger.error(f"  {aborted} file(s) were never attempted (not failures).")
    record_summary(ok=ok, overwritten=overwritten, skipped=skipped, errors=err,
                   log_file=log_file, failures=failed_files,
                   extras={"MD5 failures": md5_fail,
                           "Not attempted (run aborted)": aborted,
                           **_delete_extras()})
    return (err, False)

# --------------------------------------------─
# CONVERT IMPLEMENTATION
# --------------------------------------------─

def _convert_folder_name(args) -> str:
    """The convert path's mode 1/3 subfolder: --output-name when typed, else
    CONVERT_OUTPUT_FOLDER; "" = the direction's own folder."""
    name = getattr(args, "output_name", None)
    if name is None:
        name = CONVERT_OUTPUT_FOLDER
    return str(name or "").strip()


def resolve_output_convert(src_path: Path, mode: int, output_name: str, suffix: str,
                           ext: str, rename_from: str = "", rename_to: str = "",
                           output_root: Path = None, decode: bool = False,
                           single_file: bool = False) -> Path:
    """Where the convert path writes src_path. output_name is the EFFECTIVE
    mode 1/3 subfolder (_convert_folder_name: --output-name, else
    CONVERT_OUTPUT_FOLDER); "" = the direction's own folder
    (CONVERTED_JXL_FOLDER / RECOVERED_JPEG_FOLDER). Other modes ignore it."""
    stem = src_path.stem
    if rename_from and rename_from in stem:
        stem = stem.replace(rename_from, rename_to, 1)

    # Determine folder names based on direction
    conv_folder = RECOVERED_JPEG_FOLDER if decode else CONVERTED_JXL_FOLDER
    sibling_folder = JPEG_SIBLING_FOLDER if decode else JXL_SIBLING_FOLDER
    sfx_from = JXL_SUFFIX_TO_REPLACE if decode else JPEG_SUFFIX_TO_REPLACE
    sfx_to = JPEG_SUFFIX_REPLACE_DEC if decode else JXL_SUFFIX_REPLACE
    exp_out = EXPORT_JPEG_FOLDER if decode else EXPORT_JXL_FOLDER

    # Anchor for the modes-4/5 outside-the-tree warning. Callers disagree on
    # what output_root means for a single-file run: cmd_convert passes the
    # file's PARENT, cmd_auto passes the FILE itself — cover both (the
    # single_file flag is what makes the anchor climb at all; item 29).
    _warn_anchor = None
    if output_root:
        _root = Path(output_root)
        if single_file:
            _warn_anchor = _root.parent.parent if _root.is_file() else _root.parent
        else:
            _warn_anchor = _root

    if mode == 0:
        if output_root and Path(output_root) != src_path.parent:
            return Path(output_root) / f"{stem}.{ext}"
        return src_path.parent / f"{stem}.{ext}"
    elif mode == 1:
        # Subfolder inside each source folder (aligned with transcode mode 1).
        # The effective name (--output-name, else CONVERT_OUTPUT_FOLDER);
        # empty = the direction's own folder.
        folder = output_name or conv_folder
        return src_path.parent / folder / f"{stem}.{ext}"
    elif mode == 2:
        if output_root:
            return Path(output_root) / f"{stem}.{ext}"
        if suffix:
            # Opt-in: per-folder sibling "<folder><suffix>/"
            new_folder = src_path.parent.name + suffix
            return src_path.parent.parent / new_folder / f"{stem}.{ext}"
        # Default: flat into the input root (same layout as the transcode path)
        return src_path.parent / f"{stem}.{ext}"
    elif mode == 3:
        # Subfolder inside each source folder, recursive variant (aligned with
        # transcode mode 3). Previously this flattened every recursively-found
        # file into a single <input>/converted/ folder, causing cross-folder
        # name collisions.
        folder = output_name or conv_folder
        return src_path.parent / folder / f"{stem}.{ext}"
    elif mode == 4:
        # Folder suffix replacement (aligned with encoder/decoder mode 4)
        old_name = src_path.parent.name
        new_name = _replace_suffix_token(old_name, sfx_from, sfx_to)
        if new_name == old_name:
            new_name = old_name + "_" + sfx_to
            logger.warning(f"'{sfx_from}' not found as a token in '{old_name}', using '{new_name}'")
        result = src_path.parent.parent / new_name / f"{stem}.{ext}"
        if _warn_anchor and not _is_relative_to(result, _warn_anchor):
            logger.warning(f"Output outside input tree: {src_path.name} -> {result}")
        return result
    elif mode == 5:
        # Sibling folder (e.g., JXL_jpeg/ or JPEG_recovered/) — aligned with
        # encoder/decoder mode 5
        result = src_path.parent.parent / sibling_folder / f"{stem}.{ext}"
        if _warn_anchor and not _is_relative_to(result, _warn_anchor):
            logger.warning(f"Output outside input tree: {src_path.name} -> {result}")
        return result
    elif mode in (6, 7):
        # Export marker modes - only process files INSIDE export marker folder
        # Match only path *directory* parts (parts[:-1]); a file whose own
        # name happens to start/end with the marker is not an anchor.
        src_path = Path(os.path.abspath(src_path))          # A-060
        parts = src_path.parts
        marker_lower = EXPORT_MARKER.lower()
        # Match folders starting or ending with EXPORT_MARKER case-insensitively
        export_idx = _marker_anchor_index(parts[:-1], output_root, marker_lower)
        if export_idx is None:
            return None  # Skip files outside export marker folder
        export_dir = Path(*parts[:export_idx + 1])
        if mode == 6:
            # Mode 6: any file inside export marker folder
            rel_parts = src_path.relative_to(export_dir).parts
            if not rel_parts:
                return None  # The marker matched the filename itself
            rel = Path(*rel_parts[1:]) if len(rel_parts) > 1 else Path(rel_parts[0])
        else:
            # Mode 7: only files inside export marker / EXPORT_JPEG_SUBFOLDER
            if EXPORT_JPEG_SUBFOLDER:
                # Case-insensitive match on the subfolder component
                # (Path.relative_to is case-sensitive on Linux; the encoder/
                # decoder resolvers use the same rule).
                rel_parts = src_path.relative_to(export_dir).parts
                if not rel_parts or rel_parts[0].lower() != EXPORT_JPEG_SUBFOLDER.lower():
                    return None  # Not in the specific subfolder
                rel = Path(*rel_parts[1:]) if len(rel_parts) > 1 else Path(src_path.name)
            else:
                rel_parts = src_path.relative_to(export_dir).parts
                if not rel_parts:
                    return None  # The marker matched the filename itself
                rel = Path(*rel_parts[1:]) if len(rel_parts) > 1 else Path(rel_parts[0])
        # The renamed stem (rename_from/rename_to, computed at the top of this
        # function) must replace the filename component of rel — otherwise
        # modes 6/7 silently ignore the rename.
        rel = rel.parent / f"{stem}{rel.suffix}"
        return export_dir / exp_out / rel.with_suffix(f".{ext}")
    elif mode == 8:
        # In-place (same as mode 0)
        return src_path.parent / f"{stem}.{ext}"
    else:
        raise ValueError(f"Invalid convert mode: {mode}")

def encode_to_jxl(src_path: Path, write_path: Path, final_path: Path, 
                  effort: int, distance: float, reconvert_val: bool, smart: bool) -> tuple:
    """Convert any image (JPEG/PNG) to JXL."""
    _note_handled([(src_path, final_path)])         # round 126: the list's folder
    # The pool submits every task up front, so a run that has given up cannot
    # stop scheduling — it stops HERE instead. Queued files return untouched
    # and are reported as "not attempted", never as errors.
    _why = _aborted()
    if _why:
        return (str(src_path), "aborted", _why, None)

    # Use should_process for consistent logic
    if not should_process(src_path, final_path, smart, reconvert_val):
        n, total = next_count()
        if smart:
            logger.info(f"[{n}/{total}] SKIP (up to date) | {src_path.name}")
        else:
            logger.info(f"[{n}/{total}] SKIP (exists) | {src_path.name}")
        _note_existing_leftout(src_path, final_path)        # round 126
        return (str(src_path), "skipped", str(final_path), None)
    
    overwritten, _unreadable = _existing_output_or_error(src_path, final_path)
    if _unreadable:
        return _unreadable

    # Initialized BEFORE any statement that can raise (mkdir, the codec
    # itself) so the except handler always has them.
    output_dirty = False
    # Never write under the final name without staging (see
    # encode_one_transcode): uuid temp beside the final + atomic os.replace
    # after the integrity check. ".tmp" suffix per the item-26 rule: no
    # orphan beside the final is adoptable as real input; cjxl defaults to
    # the JXL writer for an unknown extension.
    _promote_local = write_path == final_path
    if _promote_local:
        write_path = final_path.parent / f"{uuid.uuid4().hex}_{final_path.name}.tmp"
    _pre_identity = _capture_output_identity(write_path, final_path)

    try:
        write_path.parent.mkdir(parents=True, exist_ok=True)
        _at_read = _stat_identity(src_path)     # #1114: before the first read

        # Build cjxl command
        cmd = (["cjxl", str(src_path), str(write_path), "--effort", str(effort), "-d", str(distance)]
               + _metadata_boxes_flag())
        # By content, not by name (A-020): a JPEG named .png at d=0 is a jbrd
        # archive too and needs _jpeg_archive_flags (#669). cjxl reads by
        # content as well. An unreadable source raises: the file's error.
        is_jpeg_input = _is_jpeg_file(src_path)
        # --lossless_jpeg=0 only for d>0 (convert = pixel re-encode). At d=0
        # the cjxl default (lossless_jpeg=1) yields a CONTAINER with jbrd —
        # which the integrity gate requires, and which makes a d=0 "convert"
        # behave as a lossless transcode (noted in the log).
        if distance > 0:
            cmd.append("--lossless_jpeg=0")
            # cjxl 0.13 drops an all-opaque alpha from a lossy encode (#670).
            cmd += _keep_alpha_flags("cjxl")
        elif is_jpeg_input:
            logger.debug("d=0 on the convert path behaves as lossless transcode (jbrd kept)")
            # A jbrd archive like the lossless transcode's: rebuildable by
            # every djxl (#669).
            cmd += _jpeg_archive_flags()

        # Add container flag for metadata support (needed for EXIF in IrfanView).
        # Lossy only (d>0) for JPEG inputs: on lossless it changes how the ICC
        # is stored and breaks color display in IrfanView (same rule as the
        # TIFF encoder), and cjxl --lossless_jpeg=1 already yields a container.
        # NON-JPEG inputs (PNG...) ALWAYS need it: at d=0 cjxl writes a bare
        # codestream that exiftool cannot inject metadata into — and the
        # integrity gate (container required) would reject our own output.
        if not is_jpeg_input or (FORCE_CONTAINER_FOR_LOSSY and distance > 0):
            cmd.append("--container=1")

        # [libjxl >= 0.12] optional --buffering (off by default; see CJXL_BUFFERING)
        cmd += _cjxl_buffering_flag()

        # Round 114 (U-02, U-03; the owner's decision D-2): a PIXEL encode of a
        # damaged JPEG or PNG is an error, nothing written, the source kept.
        # cjxl reads both and exits 0 -- a cut JPEG comes out grey from the
        # cut on, a PNG whose IDAT fails its checksum garbled. Proven before
        # cjxl runs, by content (_image_damage). A JPEG at d=0 is a jbrd
        # archive of its very bytes (the lossless route, unchanged).
        _pixel_encode = not (is_jpeg_input and distance == 0)
        if _pixel_encode:
            _damage = _image_damage(src_path)
            if _damage:
                # A JPEG cjxl's strict reader refuses may be sound (checker
                # B-4): say "cannot be proven whole", not "damaged".
                if _damage.startswith(_common.READ_ERROR_PREFIX):
                    # Fix pass 3 (m1 of its check): not read is not damaged.
                    raise _NPFailure(NP_ENVIRONMENT, f"{_damage} -- not converted")
                _lead = ("the image cannot be proven whole"
                         if _damage.startswith(_JPEG_UNPROVEN)
                         else "the image is damaged or cut short")
                raise _NPFailure(NP_DAMAGED, f"{_lead} ({_damage}) -- not converted")

        output_dirty = True
        r = _run_captured(cmd, CODEC_TIMEOUT)
        if r.returncode != 0:
            raise RuntimeError(f"cjxl: {_stderr_tail(r.stderr)}")
        # A library warning with exit 0 (libpng's ADLER32, libjpeg's
        # "Corrupt JPEG data"): the picture read was not the file's whole.
        _said = _codec_damage_warning(r.stderr) if _pixel_encode else None
        if _said:
            raise _NPFailure(NP_DAMAGED, f"the image is damaged or cut short (cjxl: "
                                         f"{_said}) -- not converted")

        src_md5 = md5_of_file(src_path) if STORE_MD5 else None
        # Preserve EXIF/XMP/IPTC metadata that cjxl may drop in lossy mode —
        # but NEVER into a jbrd-carrying JXL. _copy_metadata's
        # `-tagsfromfile -xmp:all` REWRITES the XMP inside the container, and
        # on a jbrd container that re-serialization breaks
        # `djxl --reconstruct_jpeg` (exiftool reorders the rdf:Description
        # blocks): the original JPEG silently stops being bit-exactly
        # recoverable while every structural check still passes — the exact
        # v2.0.0+ data-loss class this box-guard exists for (reproduced in the
        # 2026-09-21 audit, item 1). At d=0 on a JPEG input cjxl keeps the
        # jbrd box AND the original metadata, so the copy is not needed there;
        # at d>0 there is no jbrd and the copy runs as before.
        # Provenance markers live under the same guard: the appended XMP
        # breaks reconstruction the same way (see encode_one_transcode).
        # A failure here is an ERROR for the file (#571): the except below
        # removes the output and the source stays. It used to be logged at
        # DEBUG, and --delete-source then deleted a source whose output had
        # lost its IPTC or its provenance markers.
        _pixel_reencode = False
        # A-041: a box that could not be read is "cannot tell" — never
        # "no jbrd", or the metadata copy below rewrites the XMP INSIDE a
        # jbrd container. The except below removes the output.
        _jb_written = _jbrd_box_state(write_path)
        if _jb_written is None:
            raise RuntimeError("the JXL just written could not be read back to check "
                               "its jbrd box (locked by another program, or gone?) — "
                               "cannot tell whether it is a lossless archive")
        if not _jb_written:
            try:
                _write_converted_metadata(src_path, write_path, distance, effort,
                                          name=final_path.name)
            except RuntimeError as _e_meta:
                # Round 121: the EXIF is written as stored, last, and cjxl's
                # copy of it is taken out first, so a malformed EXIF (a broken
                # IFD1, #639) no longer stops the writes before it: the
                # second encode without that copy is gone. A failure is the
                # file's error; never `-m` (#571), nothing is deleted.
                raise RuntimeError(_with_makernote_hint(
                    str(_e_meta), (src_path, write_path, final_path))) from None
            _pixel_reencode = is_jpeg_input

        # Reorder boxes for IrfanView compatibility — must be the LAST mutation,
        # otherwise exiftool re-appends metadata boxes after the codestream.
        reorder_jxl_boxes(write_path)

        # Validate EVERY successful output (rc=0 does not guarantee a
        # well-formed file).
        if not _verify_file_integrity(write_path):
            raise RuntimeError("cjxl returned 0 but the output failed the integrity check")
        # #1114: before the metadata and pixel checks, whose verdict on a
        # source saved again would name another cause.
        _refuse_if_changed_while_encoded(src_path, _at_read)

        # A d=0 --force-convert JPEG yields a jbrd container, which by design
        # carries NO XMP markers (they break djxl --reconstruct_jpeg): its
        # provenance is the checksums.md5 db instead. Record the same entries
        # encode_one_transcode records when STORE_MD5 — otherwise the second
        # run in a collapsing mode with --delete-source fails closed with the
        # misleading "no checksum to prove it (was it written with --no-md5?)".
        jxl_md5 = None
        _jb_final = _jbrd_box_state(write_path)
        if _jb_final is None:
            raise RuntimeError("the JXL could not be read back to check its jbrd box "
                               "(locked by another program, or gone?) — cannot tell "
                               "whether it is a lossless archive")
        if not _jb_final:
            # Round 115: a pixel encode names its own codestream after its
            # last mutation (the box reorder); else it is this file's error.
            _cs_own = _own_codesum_problem(write_path)
            if _cs_own:
                raise RuntimeError(_cs_own)
            # Round 117 (U-29): what the JXL carries of its JPEG/PNG, tag by
            # tag: one INFO line. Round 124 (D-5): an unexpected difference
            # raises (_MetadataMismatch, the file's error); one the route
            # reports holds the source (_delete_converted_sources).
            # Never on the jbrd route: that archive is the JPEG bit for bit.
            # The route by the source's content, as cjxl read it (A-020):
            # a kind it could not name gave a route the verifier did not know
            # (N-9 of round 117's check).
            _metadata_check(src_path, write_path,
                            "jpeg->jxl" if is_jpeg_input else "png->jxl",
                            name=final_path.name)
            # Round 126 (the owner's decisions 5 and 6): the pixels of a
            # pixel encode are compared with its source in EVERY run, not
            # only inside the delete gate (N-15: a JXL below the PSNR floor
            # was written with "OK"). One that is not the picture never
            # takes its final name: it is set aside as
            # <name>_jxlphoto-error.jxl, the file's error, and the next run
            # converts the source again -- the encoder's #701. One that
            # cannot be compared (a lossy ICC profile, a CMYK JPEG, no
            # numpy) is said and listed, never an error. The verdict is
            # remembered for this run's delete gate (_pixel_verdict).
            _px_why = _converted_pixels_keep_reason(src_path, write_path, any_name=True,
                                                    distance=distance)
            if _px_why and _px_why.startswith(_NOT_THE_PICTURE.split("{")[0]):
                # Saved again since the check above: that is the cause.
                _refuse_if_changed_while_encoded(src_path, _at_read)
                _where = _set_failed_output_aside(write_path, final=final_path)
                output_dirty = False
                _note_not_perfect(src_path, NP_PIXELS, _px_why[len("KEEP ("):-1],
                                  output=final_path, action=f"source kept; {_where}")
                raise RuntimeError(
                    f"the pixel check failed ({_px_why[len('KEEP ('):-1]}): the source is "
                    f"kept, {_where}, and the next run converts it again")
            _remember_pixel_verdict(src_path, write_path, final_path, _px_why)
            if _px_why:
                _px_said = _px_why[len("KEEP ("):-1] if _px_why.startswith("KEEP (") else _px_why
                logger.warning(f"  >Pixels not compared | {final_path.name} | {_px_said}")
                _note_not_perfect(src_path, NP_PIXELS, _px_said, output=final_path,
                                  action="output written; its pixels were not compared")
        jbrd_lines = bool(STORE_MD5 and src_md5 and _jb_final)
        if jbrd_lines:
            # Hashed AFTER reorder_jxl_boxes + the integrity check, so it is
            # the exact bytes that reach the destination.
            jxl_md5 = md5_of_file(write_path)
            if not _promote_local:
                checksum_path = write_path.parent / final_path.name
                store_md5_db(checksum_path, src_md5)
                store_jxl_self_hash_db(checksum_path, jxl_md5)

        if _promote_local:
            _refuse_if_source_changed(src_path, final_path)     # A-017
            _refuse_if_changed_while_encoded(src_path, _at_read)
            _why = _take_waiting_lines(final_path)
            if _why:
                raise RuntimeError(f"REFUSED to write {final_path.name}: {_why}")
            try:
                _swap_into_place(write_path, final_path)
            except BaseException:
                _old_archive_back(final_path)
                raise
            _new_export_landed(final_path)
            if jbrd_lines:
                # After the swap, never before it (#556; see encode_one_transcode).
                _file_checksum_lines(final_path, src_md5, jxl_md5)
        _warn_if_source_gone(src_path, _at_read)

        n, total = next_count()
        label = "RECONVERT" if overwritten else "OK"
        logger.info(f"[{n}/{total}] {label} | {src_path.name} -> {final_path.name}")
        # #641: a pixel re-encode holds the first image of the JPEG only. An
        # HDR gain map after it is not in this JXL: said per file, and the
        # delete gates keep such a JPEG (_gain_map_keep_reason).
        if _pixel_reencode:
            # Round 116 (checker N-2): ONE line per JPEG, whatever it holds
            # (gain map, data after the picture, header segments).
            _note_jpeg_left_out(src_path, final_path)
        elif not _jb_written:
            _note_png_chunks_left_out(src_path, final_path)     # round 116 (U-16)
        # result[4] carries the JXL self-hash so process_group_convert can
        # file it next to the source hash at the destination (staging runs).
        return (str(src_path), "reconvert" if overwritten else "ok", str(final_path),
                src_md5, jxl_md5)
    except Exception as e:
        # Remove any partial output produced by THIS run (identity-checked) so
        # the next run does not mistake it for a completed conversion — but
        # never a good pre-existing file the codec never touched.
        if output_dirty:
            _delete_partial_if_written(write_path, final_path, _pre_identity)
        n, total = next_count()
        logger.error(f"[{n}/{total}] ERROR | {src_path.name} | {e}")
        # Was the disk the real cause? The codec exits 0 while writing a
        # truncated file when the volume is full, so this arrives as an
        # integrity failure with nothing pointing at the drive.
        try:
            _need = src_path.stat().st_size
        except OSError:
            _need = 0
        _abort_if_disk_full(write_path.parent, _need)
        _note_encode_failure(src_path, e, final_path,       # round 127 fix pass 2 (B1)
                             lossless=distance == 0)
        return (str(src_path), "error", str(e), None)


_png_chunk_types = _common._png_chunk_types


_JXLINFO_NOTES = set()
# The last answers of _jxlinfo_text, keyed by (path, size, mtime): one file is
# asked several times in a row (colour, orientation, delete gate).
_JXLINFO_CACHE = {}
_JXLINFO_CACHE_LOCK = threading.Lock()
_JXLINFO_CACHE_MAX = 256


def _jxlinfo_text(*a, **k): return _common._jxlinfo_text(_G, *a, **k)


def _jxl_is_animation(*a, **k): return _common._jxl_is_animation(_G, *a, **k)


_codestream_orientation = _common._codestream_orientation


_codestream_head = _common._codestream_head


_header_orientation = _common._header_orientation


def _jxl_orientation(*a, **k): return _common._jxl_orientation(_G, *a, **k)


def _orientation_reset_args(*a, **k): return _common._orientation_reset_args(_G, *a, **k)


# ImageMagick operations that put upright pixels back into the order a JPEG
# with EXIF Orientation n stored them in — the inverse of each orientation,
# every one an exact permutation (checked against -auto-orient, 2026-11-10).
_UNROTATE_MAGICK = {2: ["-flop"], 3: ["-rotate", "180"], 4: ["-flip"],
                    5: ["-transpose"], 6: ["-rotate", "270"],
                    7: ["-transverse"], 8: ["-rotate", "90"]}


def _xmp_box_mentions(jxl_path, needle: bytes):
    """Whether the plain XMP box of a JXL holds `needle` (True/False), read
    in Python; None when only exiftool can tell (a Brotli-compressed XMP box,
    an XMP box over 16 MB, a file this cannot walk). A bare codestream has no
    XMP: False. Box headers are read and skipped; only the XMP is read."""
    try:
        with open(jxl_path, "rb") as f:
            first = f.read(12)
            if first[:2] == b"\xff\x0a":
                return False
            if first != _JXL_SIGNATURE:
                return None
            end = f.seek(0, 2)
            pos, found = 12, False
            while pos + 8 <= end:
                f.seek(pos)
                head = f.read(8)
                size, typ, hdr = int.from_bytes(head[:4], "big"), head[4:8], 8
                if size == 1:
                    size, hdr = int.from_bytes(f.read(8), "big"), 16
                elif size == 0:
                    size = end - pos
                if size < hdr or pos + size > end:
                    return None
                if typ == b"brob" and f.read(4) == b"xml ":
                    return None
                if typ == b"xml ":
                    if size - hdr > 16 * 1024 * 1024:
                        return None
                    found = found or needle in f.read(size - hdr)
                pos += size
            return found if pos == end else None
    except OSError:
        return None


def _stored_orientation(jxl_path):
    """The EXIF Orientation (2-8) of the JPEG this JXL's photo came from, or
    None: the codestream's own (a JXL made straight from a JPEG), else the
    jxlphoto-orientation token a recompression left (ORIENTATION_PREFIX).
    None when it is 1, unknown or unreadable — the output then stays upright,
    which is always a correct picture."""
    o = _jxl_orientation(jxl_path)
    if o in _UNROTATE_MAGICK:
        return o
    # Only a recompressed copy carries the token, and most files say so
    # without an exiftool run (one spawn per JPEG output, ~0.2 s).
    if _xmp_box_mentions(jxl_path, ORIENTATION_PREFIX.encode("ascii")) is False:
        return None
    try:
        _creator, tokens = _read_creator_and_relation(jxl_path)
    except Exception:
        return None
    for t in tokens:
        if t.startswith(ORIENTATION_PREFIX):
            v = t[len(ORIENTATION_PREFIX):]
            return int(v) if v.isdigit() and int(v) in _UNROTATE_MAGICK else None
    return None


def _stored_size_args(jxl_path, unrot, out_path) -> list:
    """exiftool arguments that put ExifImageWidth/Height of a JPEG turned
    back into its stored order (`unrot`, JPEG_ORIENTATION "original") the way
    of its pixels, or [] — the other side of A-036 (review of R7). A JXL that
    carries the orientation in its CODESTREAM has the stored sizes in its
    EXIF, copied as they are (nothing to do, no read). A recompressed copy
    (the jxlphoto-orientation token) is upright, and since 2.31.1-dev10 its
    EXIF sizes are the upright image's — one written before still has the
    stored ones, so the tags the output gets are READ: swapped only when
    both are there and lie across the pixels (640x480 pixels, 480x640 in the
    EXIF). Quarter turns only (5-8). A read that fails changes nothing: the
    picture is right either way. Round 121: read in the JXL (the EXIF the
    output gets is its block, as stored, written after this is decided) and
    the output's pixel size in the output, one exiftool command."""
    if not unrot or unrot < 5 or _jxl_orientation(jxl_path) in _UNROTATE_MAGICK:
        return []
    try:
        r = _run_exiftool_argfile(
            ["-j", "-ExifIFD:ExifImageWidth#", "-ExifIFD:ExifImageHeight#",
             "-File:ImageWidth", "-File:ImageHeight", str(jxl_path), str(out_path)],
            timeout=EXIFTOOL_TIMEOUT)
        entries = json.loads(r.stdout) if r.returncode == 0 and r.stdout else []
        d, o = entries[0], entries[1]
        ew, eh = int(d["ExifImageWidth"]), int(d["ExifImageHeight"])
        pw, ph = int(o["ImageWidth"]), int(o["ImageHeight"])
    except Exception:
        return []
    if ew != eh and pw != ph and (ew > eh) != (pw > ph):
        return [f"-ExifIFD:ExifImageWidth#={eh}", f"-ExifIFD:ExifImageHeight#={ew}"]
    return []


_reduced_by_integer_decode = _common._reduced_by_integer_decode


def _integer_decode_keep_reason(*a, **k): return _common._integer_decode_keep_reason(_G, *a, **k)


_INTEGER_DECODE_UNKNOWN = _common._INTEGER_DECODE_UNKNOWN


_djxl_icc_args = _common._djxl_icc_args


_png_has_alpha = _common._png_has_alpha


_icc_a2b_only = _common._icc_a2b_only


_decoded_in_original_space = _common._decoded_in_original_space


_xmp_icc_from_creator_tool = _common._xmp_icc_from_creator_tool


_carried_icc = _common._carried_icc


def _read_creator_and_relation(*a, **k): return _common._read_creator_and_relation(_G, *a, **k)


# What _source_tags read of each master this run (#680), keyed by path, size
# and modification time; files written in the last seconds are never kept.
_SOURCE_TAGS_CACHE = {}


def _exif_resolution(*a, **k): return _common._exif_resolution(_G, *a, **k)


def _resized_dimension_lines(*a, **k): return _common._resized_dimension_lines(_G, *a, **k)


def _jfif_density_args(jxl_path: Path):
    """The `-units`/`-density` a JPEG made from raw samples needs to carry the
    resolution the PNG route carried (#680), or None when this file must take
    the PNG route.

    djxl's PNG holds the master's EXIF, and ImageMagick takes the resolution
    from it (600 PPI in Capture One exports) for the JPEG's JFIF header; raw
    samples hold nothing, and the header said 1x1 without a unit — the same
    pixels, five bytes of the file different. Only an EXIF that gives inches
    or centimetres is handed over; no resolution, or another unit, keeps the
    PNG route (byte for byte the JPEG of before)."""
    unit, x, y = _exif_resolution(jxl_path)
    if unit in (2, 3) and isinstance(x, (int, float)) and isinstance(y, (int, float)) \
            and x > 0 and y > 0:
        return ["-units", "PixelsPerInch" if unit == 2 else "PixelsPerCentimeter",
                "-density", f"{x}x{y}"]
    return None


def _decode_in_memory_for_magick(jxl_path: Path, bits: int, icc_args: list,
                                 out_icc: Path, orig_icc: Path):
    """The ImageMagick route's decode without its 16-bit PNG (#680): djxl
    writes a PAM to stdout, read into memory; returns (magick input args,
    pixel bytes, (width, height, grey)) or None when this file keeps the PNG
    route. Raises like the PNG route when djxl fails.

    The PNG cost 232 MB in TEMP_DIR and 8.6 s of libpng deflate inside djxl
    per 45 MP master, more than half of a JPG MOBILE derivative. Only what the
    PNG did not decide takes the new route: an RGB/RGBA master that carries
    its ICC in XMP (the PNG's iCCP or sRGB chunk names the source otherwise),
    decoded in its own space (a lossy ICC blob takes the float PFM route), a
    PAM raw samples can carry (8/16 bits), an EXIF resolution to hand over
    (_jfif_density_args). Grey stays on the PNG route: its profile rides in
    the PNG's iCCP. A PNG output too (_via_magick): ImageMagick writes
    gAMA/cHRM/pHYs from what it read in a source PNG, not proven equal.

    djxl writes a PAM at the FILE's own depth whatever --bits_per_sample
    says (0.12 and 0.13; only its PNG writer obeys): the route is taken only
    when that depth is the one the PNG would have had (`bits`) — a 16-bit
    master's resized copy, and since 2.31.1-dev10 its full-size colour
    conversion too (decoded at 16 bits, A-025). An 8-bit master keeps the
    PNG route (its PAM is 8-bit): when the PNG route decoded a full-size
    conversion at 8 bits, the 16-bit samples came out up to 46 levels apart.

    Anything that goes wrong here (a read, a djxl that fails) returns None:
    the PNG route then runs exactly as before #680 and reports its own
    errors. A djxl that times out raises, as the PNG route's did — it is not
    given a second full timeout."""
    try:
        creator, tokens = _read_creator_and_relation(jxl_path)
        if not _carried_icc(creator, tokens):
            return None
        density = _jfif_density_args(jxl_path)
        if density is None:
            return None
    except Exception:
        return None
    try:
        r = _run_to_memory(["djxl", str(jxl_path), "-", "--output_format=pam"]
                           + list(icc_args), CODEC_TIMEOUT)
    except OSError:
        return None
    if r.returncode != 0 or not r.stdout:
        return None
    if _decoded_in_original_space(out_icc, orig_icc) is not True:
        return None
    head = _pam_header(r.stdout)
    raw = _pam_raw_input(r.stdout)
    if (head is None or raw is None or head[4] not in (b"RGB", b"RGB_ALPHA")
            or head[3] != (255 if bits == 8 else 65535)):
        return None
    return raw[0] + density, raw[1], (head[0], head[1], False)


_pam_header = _common._pam_header
_pam_raw_input = _common._pam_raw_input


_srgb_icc_cache = None
_srgb_icc_lock = threading.Lock()


_generated_srgb_icc = _common._generated_srgb_icc


def _get_srgb_icc_path() -> Optional[str]:
    """Return the path of a real sRGB ICC profile generated via Pillow's
    LittleCMS, or None if unavailable.

    Used for --to-srgb: `magick -colorspace sRGB` is a mathematical color-model
    conversion, not an ICC-managed transform — for wide-gamut sources
    (ProPhoto/AdobeRGB) it reinterprets more than it converts. `-profile` with
    a real sRGB ICC performs the proper gamut mapping.

    The profile is written once to a STABLE path (no per-process temp leak)
    and created under a lock (workers may race here). It is the toolkit's
    generated sRGB with its FIXED creation date (_generated_srgb_icc, #685):
    made fresh, Pillow's carries the moment it was made, so two identical
    --to-srgb outputs made on different days differed in their profile.

    The file is named after its CONTENT (jxl_photo_sRGB_<sha256>.icc), so it
    never has to replace the jxl_photo_sRGB.icc an older version left (with
    Pillow's own date): replacing that failed whenever another program had it
    open, it was read-only or another account owned it, and every --to-srgb
    file then fell back to -colorspace sRGB. A file of the content name with
    other bytes (a crash mid-write) is replaced; when even that fails, this
    process writes its own copy (….<pid>.icc, removed at exit). None only when
    no profile can be made or no file written.
    """
    global _srgb_icc_cache
    if _srgb_icc_cache is not None:
        return _srgb_icc_cache or None
    with _srgb_icc_lock:
        if _srgb_icc_cache is not None:  # re-check after acquiring the lock
            return _srgb_icc_cache or None
        try:
            profile_bytes = _generated_srgb_icc()
        except Exception:
            _srgb_icc_cache = False  # do not retry every file
            return None
        base = Path(tempfile.gettempdir()) if TEMP_DIR is None else Path(TEMP_DIR)
        stem = "jxl_photo_sRGB_" + hashlib.sha256(profile_bytes).hexdigest()[:16]

        def _holds_it(p):
            try:
                return p.read_bytes() == profile_bytes
            except OSError:
                return False

        for name in (stem + ".icc", f"{stem}.{os.getpid()}.icc"):
            icc_path = base / name
            if not _holds_it(icc_path):
                # Atomic write: a crash mid-write used to leave a truncated
                # profile cached under this stable name, failing every future
                # --to-srgb run until someone deleted it by hand.
                _part = icc_path.with_name(icc_path.name + f".{os.getpid()}.part")
                try:
                    _part.write_bytes(profile_bytes)
                    os.replace(str(_part), str(icc_path))
                except OSError:
                    pass        # another process may have written it meanwhile
                finally:
                    try:
                        _part.unlink()
                    except OSError:
                        pass
            if _holds_it(icc_path):
                if name != stem + ".icc":
                    atexit.register(_unlink_quietly, icc_path)
                _srgb_icc_cache = str(icc_path)
                return _srgb_icc_cache
        _srgb_icc_cache = False  # do not retry every file
    return None


def _unlink_quietly(path) -> None:
    try:
        Path(path).unlink()
    except OSError:
        pass


# Adobe RGB (1998)-compatible matrix/TRC profile: the SAME 500 bytes
# jxl_recompressor._adobe_rgb_icc_bytes() generates (0 difference from Adobe's
# own AdobeRGB1998.icc in 8 bits, intents 0 and 1; D65 media white, so cjxl
# records the real primaries). Stored as bytes rather than regenerated because
# the generator needs numpy, which this script does not otherwise require;
# tests/test_transcoder_adobergb.py pins it byte-for-byte to the recompressor.
_ADOBE_RGB_ICC_B64 = (
    "AAAB9GxjbXMCEAAAbW50clJHQiBYWVogAAAAAAAAAAAAAAAAYWNzcE1TRlQAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAPbWAAEAAAAA0y0AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAJZGVzYwAAAPAAAAB+Y3BydAAAAXAAAAAhd3RwdAAAAZQAAAAUclhZ"
    "WgAAAagAAAAUZ1hZWgAAAbwAAAAUYlhZWgAAAdAAAAAUclRSQwAAAeQAAAAOZ1RSQwAAAeQAAAAO"
    "YlRSQwAAAeQAAAAOZGVzYwAAAAAAAAAkQWRvYmVSR0IxOTk4LWNvbXBhdGlibGUgKGp4bC1waG90"
    "bykAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAB0ZXh0AAAAAE5vIGNvcHlyaWdodCwgdXNlIGZyZWVs"
    "eQAAAABYWVogAAAAAAAA81EAAQAAAAEWzFhZWiAAAAAAAACcGAAAT6UAAAT8WFlaIAAAAAAAADSN"
    "AACgLAAAD5VYWVogAAAAAAAAJjEAABAvAAC+m2N1cnYAAAAAAAAAAQIzAAA="
)
_adobergb_icc_cache = None
_adobergb_icc_lock = threading.Lock()

# --icc-profile spellings that mean a built-in profile (case-insensitive).
_ICC_ALIASES = {"srgb": "sRGB", "adobergb": "AdobeRGB", "adobe": "AdobeRGB",
                "adobergb1998": "AdobeRGB"}


def _get_adobergb_icc_path() -> str:
    """Stable path of the built-in Adobe RGB (1998)-compatible profile, written
    once (atomically, under a lock) like the sRGB one."""
    global _adobergb_icc_cache
    if _adobergb_icc_cache is not None:
        return _adobergb_icc_cache
    with _adobergb_icc_lock:
        if _adobergb_icc_cache is not None:
            return _adobergb_icc_cache
        data = base64.b64decode("".join(_ADOBE_RGB_ICC_B64))
        base = Path(tempfile.gettempdir()) if TEMP_DIR is None else Path(TEMP_DIR)
        icc_path = base / "jxl_photo_AdobeRGB1998-compatible.icc"
        if not icc_path.exists() or icc_path.read_bytes() != data:
            _part = icc_path.with_name(icc_path.name + f".{os.getpid()}.part")
            try:
                _part.write_bytes(data)
                os.replace(str(_part), str(icc_path))
            finally:
                try:
                    _part.unlink()
                except OSError:
                    pass
        _adobergb_icc_cache = str(icc_path)
    return _adobergb_icc_cache


_png_iccp = _common._png_iccp


# ImageMagick writes an sRGB chunk INSTEAD of the iCCP when the profile is one
# of the standard sRGB ones it recognises; with this it writes the profile.
_MAGICK_KEEP_ICCP = ["-define", "png:preserve-iCCP=true"]
# A-109: ImageMagick writes the time it made a PNG (tIME, date:create and
# date:modify text chunks): two derivatives of the same master differed by it.
_MAGICK_PNG_NO_DATE = ["-define", "png:exclude-chunks=date,time"]


def _source_profile_args(jxl_path: Path, png_path: Path, tmp_dir: Path) -> tuple:
    """(magick args, source profile path) describing the decoded pixels.

    djxl writes a PNG with an sRGB CHUNK and no iCCP for an sRGB-encoded JXL,
    and `magick -profile X` then ASSIGNS X instead of converting from sRGB:
    the colours shift silently (trap B1, measured 2026-09-25 — output
    identical to a plain assignment, 35.7 dB away from the correct
    conversion). The source profile is therefore assigned EXPLICITLY before
    any target profile, with the same precedence the recompressor uses:
    the XMP ICC (_carried_icc: the jxlphoto-iccprofile token, else the
    CreatorTool ICC of older files) > the decoded PNG's own iCCP > an sRGB
    chunk > refuse to guess.

    Returns the path of the profile that describes the pixels; a caller that
    sharpens in Lab loses it (trap B2) and must re-assign this one.
    """
    creator, _tokens = _read_creator_and_relation(jxl_path)
    icc = _carried_icc(creator, _tokens)
    if icc:
        path = tmp_dir / "src.icc"
        path.write_bytes(icc)
        return (["+profile", "*", "-profile", str(path)], path)
    chunks = _png_chunk_types(png_path)
    if "iCCP" in chunks:
        # The profile djxl wrote, read from the chunk and assigned explicitly
        # (#635): reading a PNG, ImageMagick drops an iCCP it recognises as a
        # standard sRGB profile, so it could neither hand it back ("no color
        # profile is available") nor convert from it — a target profile would
        # have been ASSIGNED (the trap of the sRGB chunk below). For any other
        # profile the assignment changes nothing.
        icc = _png_iccp(png_path)
        if not icc:
            raise RuntimeError("the decoded PNG's iCCP profile could not be read — "
                               "refusing to guess the source colour space")
        path = tmp_dir / "src_iccp.icc"
        path.write_bytes(icc)
        return (["+profile", "*", "-profile", str(path)], path)
    if "sRGB" in chunks:
        path = _get_srgb_icc_path()
        if not path:
            raise RuntimeError("the decoded PNG says sRGB but no sRGB profile is "
                               "available (Pillow missing?) — refusing to guess")
        return (["+profile", "*", "-profile", str(path)], Path(path))
    raise RuntimeError("cannot tell the source colour space (no XMP ICC, no iCCP, "
                       "no sRGB chunk) — refusing to guess")


_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
# Chunks that describe a PNG's colour space; an iCCP replaces all of them.
# cICP too: PNG 3rd edition gives it precedence over iCCP, so a reader that
# knows it would keep showing the old space (djxl 0.12 writes sRGB/gAMA/cHRM
# for the SDR masters measured on 2026-11-04, not cICP; 261104 review, S2).
_PNG_COLOUR_CHUNKS = (b"iCCP", b"sRGB", b"gAMA", b"cHRM", b"cICP")
_JPEG_ICC_HEADER = b"ICC_PROFILE\x00"
_JPEG_ICC_CHUNK = 65519        # 65535 - 2 (length) - 14 (header + seq + count)


def _png_chunk(name: bytes, data: bytes) -> bytes:
    return (struct.pack(">I", len(data)) + name + data
            + struct.pack(">I", zlib.crc32(name + data) & 0xFFFFFFFF))


def _png_replace_icc(path: Path, icc: bytes) -> bool:
    """Make `icc` the colour profile of the PNG at `path`, pixels untouched:
    its iCCP/sRGB/gAMA/cHRM chunks go, one iCCP goes right after the IHDR.
    Streamed through a temp beside the file + os.replace. False (file left
    alone) when it already carries exactly that profile."""
    path = Path(path)
    with open(path, "rb") as f:
        if f.read(8) != _PNG_SIGNATURE:
            raise RuntimeError(f"not a PNG: {path.name}")
        while True:
            head = f.read(8)
            if len(head) < 8:
                break
            n, name = struct.unpack(">I", head[:4])[0], head[4:8]
            if name == b"iCCP":
                data = f.read(n)
                try:
                    if zlib.decompress(data[data.index(b"\x00") + 2:]) == icc:
                        return False
                except (ValueError, zlib.error):
                    pass
                break
            if name == b"IDAT":
                break
            f.seek(n + 4, 1)
    tmp = path.parent / f"{uuid.uuid4().hex}_{path.name}.tmp"
    try:
        with open(path, "rb") as src, open(tmp, "wb") as dst:
            dst.write(src.read(8))
            while True:
                head = src.read(8)
                if len(head) < 8:
                    break
                n, name = struct.unpack(">I", head[:4])[0], head[4:8]
                if name in _PNG_COLOUR_CHUNKS:
                    src.seek(n + 4, 1)
                    continue
                dst.write(head)
                shutil.copyfileobj(_LimitedReader(src, n + 4), dst)
                if name == b"IHDR":
                    dst.write(_png_chunk(b"iCCP", b"ICC Profile\x00\x00"
                                         + zlib.compress(icc)))
        os.replace(str(tmp), str(path))
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    return True


class _LimitedReader:
    """read() at most `n` bytes from `f` (for shutil.copyfileobj)."""

    def __init__(self, f, n):
        self.f, self.left = f, n

    def read(self, size=-1):
        if self.left <= 0:
            return b""
        size = self.left if size is None or size < 0 else min(size, self.left)
        data = self.f.read(size)
        self.left -= len(data)
        return data


def _jpeg_header_segments(f):
    """[(marker, payload)] of a JPEG's segments up to (not including) SOS, the
    file positioned at the SOS marker. Raises on anything but a JPEG."""
    if f.read(2) != b"\xff\xd8":
        raise RuntimeError("not a JPEG")
    segs = []
    while True:
        m = f.read(2)
        if len(m) < 2 or m[0] != 0xFF:
            raise RuntimeError("malformed JPEG marker")
        while m[1] == 0xFF:                       # fill bytes
            m = m[:1] + f.read(1)
        if m[1] == 0xDA:                          # SOS: entropy data follows
            f.seek(-2, 1)
            return segs
        if m[1] in (0x01,) or 0xD0 <= m[1] <= 0xD7:
            segs.append((m[1], b""))
            continue
        ln = struct.unpack(">H", f.read(2))[0]
        segs.append((m[1], f.read(ln - 2)))


def _jpeg_components(path: Path):
    """Number of colour components of a JPEG (from its SOFn), or None."""
    try:
        with open(path, "rb") as f:
            for marker, payload in _jpeg_header_segments(f):
                if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                    return payload[5] if len(payload) > 5 else None
    except (OSError, RuntimeError, struct.error):
        return None
    return None


def _jpeg_replace_icc(path: Path, icc: bytes) -> bool:
    """Make `icc` the colour profile of the JPEG at `path`, the image data
    untouched: its APP2 ICC_PROFILE segments go, new ones go right after the
    leading APP0/APP1 segments. Temp beside the file + os.replace. False (file
    left alone) when it already carries exactly that profile."""
    path = Path(path)
    with open(path, "rb") as f:
        segs = _jpeg_header_segments(f)
    old = sorted((p[12], p[14:]) for m, p in segs
                 if m == 0xE2 and p[:12] == _JPEG_ICC_HEADER and len(p) >= 14)
    if old and b"".join(d for _s, d in old) == icc:
        return False
    pieces = [icc[i:i + _JPEG_ICC_CHUNK] for i in range(0, len(icc), _JPEG_ICC_CHUNK)]
    if len(pieces) > 255:
        raise RuntimeError("ICC profile too large for a JPEG")
    app2 = [b"\xff\xe2" + struct.pack(">H", 2 + 14 + len(d)) + _JPEG_ICC_HEADER
            + bytes((i + 1, len(pieces))) + d for i, d in enumerate(pieces)]
    tmp = path.parent / f"{uuid.uuid4().hex}_{path.name}.tmp"
    try:
        with open(path, "rb") as src, open(tmp, "wb") as dst:
            segs = _jpeg_header_segments(src)        # src now at the SOS
            dst.write(b"\xff\xd8")
            placed = False
            for marker, payload in segs:
                if marker == 0xE2 and payload[:12] == _JPEG_ICC_HEADER:
                    continue
                if not placed and marker not in (0xE0, 0xE1):
                    dst.write(b"".join(app2))
                    placed = True
                if marker == 0x01 or 0xD0 <= marker <= 0xD7:
                    dst.write(bytes((0xFF, marker)))
                else:
                    dst.write(bytes((0xFF, marker)) + struct.pack(">H", len(payload) + 2)
                              + payload)
            if not placed:
                dst.write(b"".join(app2))
            shutil.copyfileobj(src, dst)
        os.replace(str(tmp), str(path))
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    return True


# What djxl writes into a PNG for the EXIF/XMP/IPTC of the JXL: text chunks
# with these keywords, not the standard eXIf / XML:com.adobe.xmp.
_DJXL_PNG_PROFILES = (b"Raw profile type exif\x00", b"Raw profile type xmp\x00",
                      b"Raw profile type iptc\x00", b"Raw profile type APP1\x00",
                      b"Raw profile type 8bim\x00")
_PNG_TEXT_CHUNKS = (b"tEXt", b"zTXt", b"iTXt")
_JPEG_APP1_METADATA = (b"Exif\x00\x00", b"http://ns.adobe.com/xap/1.0/\x00",
                       b"http://ns.adobe.com/xmp/extension/\x00")


def _codec_png_chunk(name: bytes, key: bytes) -> bool:
    """A chunk djxl or ImageMagick wrote into a decoded PNG that the metadata
    copy replaces (_drop_djxl_png_profiles): djxl's raw profiles, eXIf, any
    text chunk, ImageMagick's orNT."""
    return (key.startswith(_DJXL_PNG_PROFILES) or name in _PNG_TEXT_CHUNKS
            or name in (b"eXIf", b"orNT"))


def _drop_djxl_png_profiles(path: Path) -> bool:
    """Remove the 'Raw profile type exif/xmp/...' text chunks djxl wrote into
    the PNG at `path` (#630), pixels and every other chunk untouched: exiftool
    fails on a PNG that holds such an EXIF chunk and no XMP one (`IFD0 pointer
    references previous IFD0 directory`), and a PNG it could write kept two
    EXIF blocks. The metadata copy from the JXL then writes one standard eXIf
    and one XMP. Round 121: a standard eXIf chunk goes too -- the JXL's own
    block, as stored, replaces it (_copy_metadata). Round 124: so does EVERY
    text chunk and ImageMagick's orNT -- on its route ImageMagick writes each
    property it parsed from djxl's chunks as a tEXt of its own (exif:*,
    crs:*, xmp:*, 'Raw profile type icc', measured: 148 chunks the JXL never
    held, on 52 of 71 real colour exports) and the orientation it assumed;
    the metadata copy writes the XMP and the EXIF afterwards, and a PNG's
    own text chunks come back from its tokens (_restore_png_chunks). Temp
    beside the file + os.replace. True when a chunk went."""
    path = Path(path)
    found = False
    with open(path, "rb") as f:
        if f.read(8) != _PNG_SIGNATURE:
            raise RuntimeError(f"not a PNG: {path.name}")
        while not found:
            head = f.read(8)
            if len(head) < 8:
                break
            n, name = struct.unpack(">I", head[:4])[0], head[4:8]
            key = f.read(min(n, 32)) if name in _PNG_TEXT_CHUNKS else b""
            found = _codec_png_chunk(name, key)
            f.seek(n + 4 - len(key), 1)
    if not found:
        return False
    tmp = path.parent / f"{uuid.uuid4().hex}_{path.name}.tmp"
    try:
        with open(path, "rb") as src, open(tmp, "wb") as dst:
            dst.write(src.read(8))
            while True:
                head = src.read(8)
                if len(head) < 8:
                    break
                n, name = struct.unpack(">I", head[:4])[0], head[4:8]
                key = src.read(min(n, 32)) if name in _PNG_TEXT_CHUNKS else b""
                if _codec_png_chunk(name, key):
                    src.seek(n + 4 - len(key), 1)
                    continue
                dst.write(head + key)
                shutil.copyfileobj(_LimitedReader(src, n + 4 - len(key)), dst)
        os.replace(str(tmp), str(path))
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    return True


def _jpeg_codec_metadata(marker: int, payload: bytes) -> bool:
    """An APP1 Exif/XMP or APP13 Photoshop (IPTC) segment."""
    return ((marker == 0xE1 and payload.startswith(_JPEG_APP1_METADATA))
            or (marker == 0xED and payload.startswith(b"Photoshop 3.0\x00")))


def _drop_jpeg_codec_metadata(path: Path) -> bool:
    """Remove the EXIF, XMP and IPTC segments a codec copied into the JPEG at
    `path` (#631), image data and every other segment (JFIF, ICC, Adobe)
    untouched: djxl and ImageMagick carry a malformed EXIF over as a block,
    and exiftool then cannot rewrite it. Temp beside the file + os.replace.
    True when a segment went."""
    path = Path(path)
    with open(path, "rb") as f:
        segs = _jpeg_header_segments(f)
    if not any(_jpeg_codec_metadata(m, p) for m, p in segs):
        return False
    tmp = path.parent / f"{uuid.uuid4().hex}_{path.name}.tmp"
    try:
        with open(path, "rb") as src, open(tmp, "wb") as dst:
            segs = _jpeg_header_segments(src)        # src now at the SOS
            dst.write(b"\xff\xd8")
            for marker, payload in segs:
                if _jpeg_codec_metadata(marker, payload):
                    continue
                if marker == 0x01 or 0xD0 <= marker <= 0xD7:
                    dst.write(bytes((0xFF, marker)))
                else:
                    dst.write(bytes((0xFF, marker)) + struct.pack(">H", len(payload) + 2)
                              + payload)
            shutil.copyfileobj(src, dst)
        os.replace(str(tmp), str(path))
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    return True


def _relabel_with_carried_icc(jxl_path: Path, out_path: Path, is_png: bool) -> bool:
    """Give a direct djxl JPEG/PNG the profile the master carries in XMP
    (_carried_icc), pixels untouched (#568). Only when djxl decoded in the
    file's own space — the caller checks — and when the profile fits the
    output's channels (an RGB profile on a grey file is invalid). True when
    the output was relabelled."""
    creator, tokens = _read_creator_and_relation(jxl_path)
    icc = _carried_icc(creator, tokens)
    if not icc or len(icc) < 20:
        return False
    grey = (_png_is_grayscale(out_path) if is_png
            else _jpeg_components(out_path) == 1)
    if icc[16:20] != (b"GRAY" if grey else b"RGB "):
        return False
    return (_png_replace_icc if is_png else _jpeg_replace_icc)(out_path, icc)


def _verify_profile_in_output(path: Path, is_png: bool) -> None:
    """Fail closed when a colour-converted output lost its ICC profile.

    ImageMagick can write the converted image without the profile (the
    Lab-sharpening and -strip traps A1/A2/B2), and without it the file is
    silently labelled as sRGB by every reader.
    """
    if is_png:
        if "iCCP" not in _png_chunk_types(path):
            # Same wording as the recompressor's _derive_pixels.
            raise RuntimeError("ImageMagick wrote the converted image without its ICC "
                               "profile — refusing to encode it as the wrong colour space")
        return
    r = _run_exiftool_argfile(
        ["-j", "-s", "-s", "-ICC_Profile:ProfileDescription", str(path)], timeout=EXIFTOOL_TIMEOUT)
    if not r.stdout:
        raise RuntimeError(f"exiftool could not read the output profile (rc={r.returncode})")
    entry = json.loads(r.stdout)[0]
    if not entry.get("ProfileDescription"):
        raise RuntimeError("ImageMagick wrote the converted image without its ICC "
                           "profile — refusing to deliver it as the wrong colour space")


def _magick_icc_args(output_icc: str, extra: list, tmp_dir: Path = None) -> list:
    """Build the ImageMagick color args for an output ICC.

    File path -> `-profile <file>`. The 'sRGB' built-in alias prefers a real
    sRGB profile via `-profile` (proper ICC transform); falls back to
    `-colorspace sRGB` if Pillow is unavailable.

    Round 122 (U-33): a profile FILE the user names goes to ImageMagick as a
    copy with a fixed name in this file's temp folder (`target.icc`):
    ImageMagick globs `[ ]` and `*?` in an input name (`Printer [v2].icc`
    opened `Printer 2.icc` beside it), and a path past 260 characters or one
    the ANSI code page cannot hold does not open. A copy that cannot be made
    raises (the file's error) -- never the original path as a fallback.
    """
    if output_icc == "sRGB":
        icc_path = _get_srgb_icc_path()
        if icc_path:
            return ["-profile", icc_path] + extra
        logger.debug("Pillow/ImageCms unavailable for sRGB profile; using -colorspace fallback")
        return ["-colorspace", "sRGB"] + extra
    if output_icc == "AdobeRGB":
        return ["-profile", _get_adobergb_icc_path()] + extra
    if tmp_dir is None:
        raise RuntimeError(f"--icc-profile {Path(output_icc).name}: no temp folder to "
                           f"copy the profile into (internal error)")
    target = Path(tmp_dir) / "target.icc"
    try:
        data = Path(output_icc).read_bytes()
        if not (target.is_file() and target.read_bytes() == data):
            target.write_bytes(data)
    except OSError as e:
        raise RuntimeError(f"--icc-profile {Path(output_icc).name}: could not copy the "
                           f"profile into the temp folder ({e})") from e
    return ["-profile", str(target)] + extra


_png_is_grayscale = _common._png_is_grayscale


SHARPEN_PRESETS = {
    "screen": {"sigma": 0.8, "gain": 0.6, "threshold": 0.0},    # ~ Capture One "screen"
    "print":  {"sigma": 3.24, "gain": 0.77, "threshold": 0.0},  # = Capture One "print"
}
# Calibrated 2026-09-25/26 against Capture One's DEFAULT output-sharpening
# presets: the same 4 Nikon Z7 photos (16-bit Elle V2 g2.2) exported with
# sharpening off / screen / print at 1000, 2000, 3000 px and full resolution
# (8256 px), and a grid search of this Lab-L unsharp on the "off" export.
# C1 keeps the RADIUS nearly constant in output pixels (print ~3 px at every
# size); only the screen AMOUNT falls with size (best 0.8 at 1000 px -> 0.4 at
# 8256 px). print (3.24, 0.77) is within 0.1 dB of the per-size best at every
# size; screen (0.8, 0.6) is the best fixed compromise: <= 1.6 dB from the
# per-size best (1000: -1.3, 2000: -0.7, 3000: -0.2, full: -1.6 dB).
# The ONLY place the sharpening numbers live, calibrated against Capture One's
# own output sharpening. Units are OUTPUT pixels, so one preset works at any
# output size. sigma = gaussian sigma (px), gain = unsharp amount (1.0 = 100%),
# threshold = fraction of full scale below which a difference is left alone
# (protects sky, skin and noise).


_png_size = _common._png_size


def _png_bit_depth(png_path: Path):
    """Bit depth from the IHDR (byte 24), or None. Only 25 bytes are read."""
    try:
        with open(png_path, "rb") as f:
            head = f.read(25)
    except OSError:
        return None
    if len(head) < 25 or head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return None
    return head[24]


# What says "this JPEG carries an HDR gain map": a second, smaller image after
# the picture that tells an HDR screen how much brighter each area is (Android's
# Ultra HDR, ISO 21496-1, Apple's HDR gain map). Only a pixel re-encode loses
# it: cjxl reads the first image of the file and nothing else (#641).
_GAIN_MAP_MARKS = (
    (b"urn:iso:std:iso:ts:21496:-1", "ISO 21496-1"),
    (b"http://ns.adobe.com/hdr-gain-map/1.0/", "Ultra HDR"),
    (b"urn:com:apple:photo:2020:aux:hdrgainmap", "Apple"),
    (b"http://ns.apple.com/HDRGainMap/1.0/", "Apple"),
)


def _jpeg_gain_map(path: Path):
    """The kind of HDR gain map a JPEG carries ("Ultra HDR", "ISO 21496-1",
    "Apple"), or None. The APP1/APP2 segments of the first image are read; the
    rest of the file only when it announces further images (an MPF index) and
    its own header named no gain map — Apple describes its gain map in the
    second image. A camera's MPO (preview images) has none of the marks and is
    not one. Raises OSError when the file cannot be read: "cannot tell" is the
    caller's to treat as a reason to keep the file."""
    more_images = False
    with open(path, "rb") as f:
        if f.read(2) != b"\xff\xd8":
            return None
        while True:
            head = f.read(4)
            if len(head) < 4 or head[0] != 0xFF:
                break
            marker = head[1]
            if marker == 0xFF:                        # a fill byte
                f.seek(-3, 1)
                continue
            if marker == 0x01 or 0xD0 <= marker <= 0xD8:   # no length
                f.seek(-2, 1)
                continue
            if marker in (0xDA, 0xD9):                # image data, end of image
                break
            size = struct.unpack(">H", head[2:4])[0]
            if size < 2:
                break
            if marker in (0xE1, 0xE2):
                data = f.read(size - 2)
                if data.startswith(b"MPF\x00"):
                    more_images = True
                for mark, kind in _GAIN_MAP_MARKS:
                    if mark in data:
                        return kind
            else:
                f.seek(size - 2, 1)
        if not more_images:
            return None
        f.seek(0)
        keep = max(len(m) for m, _k in _GAIN_MAP_MARKS)
        tail = b""
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                return None
            buf = tail + chunk
            for mark, kind in _GAIN_MAP_MARKS:
                if mark in buf:
                    return kind
            tail = buf[-keep:]


def _is_jpeg_file(path: Path) -> bool:
    """Is `path` a JPEG by its CONTENT (its SOI marker, FF D8 — the test
    _image_xmp_find and _coded_image_sum make), whatever its name says
    (A-020: an Ultra HDR JPEG named .png was re-encoded and deleted, its gain
    map with it)? Raises OSError when the file cannot be read: "cannot
    tell", which a delete gate turns into a keep."""
    with open(path, "rb") as f:
        return f.read(2) == b"\xff\xd8"


def _gain_map_keep_reason(src_path: Path, final_file: Path):
    """Why a JPEG converted to a JXL without a jbrd box (a pixel re-encode:
    --force-convert --from-jpeg above distance 0) must not be deleted, or None
    (#641). cjxl encodes the first image of the JPEG; an HDR gain map after it
    is not in the JXL, so the JPEG is the only copy of it. The lossless
    transcode keeps the whole file and is not judged here (its JXL has the
    jbrd box). A JPEG that cannot be read for the check is kept too. A JPEG
    is told by its content, not its name (A-020, _is_jpeg_file)."""
    if final_file is None or final_file.suffix.lower() != ".jxl":
        return None
    try:
        if not _is_jpeg_file(src_path):
            return None
    except OSError:
        return "KEEP (could not read the source to tell whether it is a JPEG)"
    _jb = _jbrd_box_state(final_file)
    if _jb is None:
        return ("KEEP (the JXL could not be read to tell whether it is a lossless "
                "archive of the whole JPEG)")
    if _jb:
        return None
    try:
        kind = _jpeg_gain_map(src_path)
    except OSError:
        return "KEEP (could not check the JPEG for an HDR gain map)"
    if kind:
        _hint = _whole_jpeg_hint(src_path, "only the lossless transcode, --force-transcode, "
                                           "keeps it")
        return (f"KEEP (the JPEG carries an HDR gain map ({kind}) this JXL does not "
                f"hold — {_hint})")
    return None


# What says "this JPEG is a Motion Photo": Google's XMP (GCamera:MotionPhoto,
# the older GCamera:MicroVideo) set to 1 — "0" says there is no video (the
# review of rc8's fixes) — or Samsung's trailer (rc8, Fable's L3).
_MOTION_PHOTO_XMP_RE = re.compile(rb"(?:MotionPhoto|MicroVideo)\s*(?:=\s*[\"']|>)\s*1")
_MOTION_PHOTO_TAIL_MARKS = (b"MotionPhoto_Data",)


def _jpeg_trailer_reason(path: Path):
    """What this JPEG holds after its first picture that no pixel re-encode
    carries, in words, or None: a Motion Photo's video (its XMP or Samsung's
    trailer says so), or data after the main image's EOI that is not padding
    and that no MPF index explains — a camera's MPO previews are, by the
    owner's call, copies of the picture; an HDR gain map is
    _jpeg_gain_map's. cjxl encodes the first image only, so a lossy JXL holds
    none of it (rc8, Fable's L3: a Motion Photo's video was lost with its
    JPEG, without a word). Raises OSError when the file cannot be read; a
    JPEG whose main image has no EOI is left to the other checks (None)."""
    end = _jpeg_main_eoi_end(path)
    if end is None:
        return None
    data = path.read_bytes()
    head, tail = data[:end], data[end:]
    if (_MOTION_PHOTO_XMP_RE.search(head)
            or any(m in tail for m in _MOTION_PHOTO_TAIL_MARKS)):
        return "a Motion Photo's video"
    if _tail_is_padding(tail):
        return None
    with open(path, "rb") as f:
        try:
            segs = _jpeg_header_segments(f)
        except (RuntimeError, struct.error):
            segs = []
    mpf = [p for m, p in segs if m == 0xE2 and p.startswith(b"MPF\x00")]
    if mpf:
        # Round 116 (U-09): an MPF index explains the data after the picture
        # only when every image it lists after the first is a preview (a
        # "Large Thumbnail"): a stereo pair, a depth map, a panorama's other
        # frames or an image of undefined type are content no pixel
        # re-encode carries. An index that cannot be read explains nothing.
        try:
            types = _mpf_image_types(mpf[0])
        except ValueError as e:
            return f"{len(tail)} bytes after the picture and an MPF index that could not be read ({e})"
        others = [t for t in types[1:] if t not in _MPF_PREVIEW_TYPES]
        if others:
            names = ", ".join(dict.fromkeys(_mpf_type_name(t) for t in others))
            return (f"{len(tail)} bytes after the picture: {len(others)} more image(s) its "
                    f"MPF index calls {names}, not a preview")
        if len(types) > 1:
            # The previews it lists explain the data after the picture only
            # when each of them IS one (checker M-1 of round 116): inside the
            # file, a complete JPEG within its declared size, smaller than the
            # picture, with nothing but padding between the picture, the
            # previews and the end of the file.
            why = _mpf_previews_problem(data, mpf[0], end, _jpeg_main_size(segs))
            if why:
                return f"{len(tail)} bytes after the picture: {why}"
            return None
    if not _tail_is_jpeg_previews(tail, head, _jpeg_main_size(segs)):
        return f"{len(tail)} bytes after the picture that no MPF index explains"
    return None


# The bytes a camera leaves between the images of its MPO that are not
# padding: a Panasonic TZ10 writes 200 bytes of a leftover buffer between the
# picture and its MPF-listed preview (measured on a real file). Up to this many
# such bytes before an MPF-listed preview are the camera's fill, not content;
# a longer gap that is not padding keeps the JPEG (round 116, checker M-1).
_MPF_FILL_MAX = 512


def _mpf_previews_problem(data: bytes, payload: bytes, end: int, main_size):
    """Why the images an MPF index lists after the picture (every one of them
    a "Large Thumbnail") do not explain the data after the picture, in words,
    or None when they do (round 116, checker M-1): each entry must lie inside
    the file and after the picture, hold a complete JPEG (SOI .. EOI) within
    its declared size, smaller than the picture on both sides, and only
    padding may lie between the picture, the images and the end of the file
    (before an image, also up to _MPF_FILL_MAX bytes of a camera's fill).
    Anything else is content a pixel re-encode does not carry."""
    base = data.find(payload) + 4            # offsets count from the byte order mark
    if base < 4:
        return "its MPF index could not be found in the file"
    n = len(data)
    spans = []
    for _t, size, off in _mpf_entries(payload)[1:]:
        start = base + off
        if off == 0 or size == 0 or start < end or start + size > n:
            return ("its MPF index lists an image outside the file or inside the picture "
                    "(a malformed index)")
        got = _jpeg_image_at(data, start)
        if got is None or got[0] > start + size:
            return "its MPF index lists a preview that is not a complete JPEG"
        if main_size is None or not (got[1][0] < main_size[0] and got[1][1] < main_size[1]):
            return "its MPF index lists a preview that is not smaller than the picture"
        if not _tail_is_padding(data[got[0]:start + size]):
            return "its MPF index lists a preview followed by other data inside its own size"
        spans.append((start, start + size))
    pos = end
    for start, stop in sorted(spans):
        if start < pos:
            return "its MPF index lists images that overlap"
        if start - pos > _MPF_FILL_MAX and not _tail_is_padding(data[pos:start]):
            return (f"{start - pos} bytes before the images its MPF index lists, which no "
                    f"index explains")
        pos = stop
    if not _tail_is_padding(data[pos:]):
        return f"{n - pos} bytes after the images its MPF index lists, which no index explains"
    return None


def _tail_is_padding(tail: bytes) -> bool:
    """Nothing but fill after the picture: zeros, 0xFF, line breaks, spaces,
    a doubled EOI (the review of rc8's fixes: a CRLF kept its JPEG)."""
    return not tail.replace(b"\xff\xd9", b"").strip(b"\x00\xff\r\n\t ")


# What, in the XMP of a JPEG, says that an image after the picture is an item
# of its own (Google's container: a depth map, a gain map, a Motion Photo's
# video; the older GDepth/GImage) -- never a preview (round 116, U-09).
_XMP_CONTAINER_MARKS = (b"http://ns.google.com/photos/1.0/container/",
                        b"Container:Directory", b"GDepth:", b"GImage:",
                        b"http://ns.google.com/photos/1.0/depthmap/",
                        b"http://ns.google.com/photos/1.0/image/")


def _jpeg_main_size(segs):
    """(width, height) of the main image from its frame header, or None."""
    for m, p in segs:
        if m in _JPEG_SOF_MARKERS and len(p) >= 5:
            return struct.unpack(">H", p[3:5])[0], struct.unpack(">H", p[1:3])[0]
    return None


def _jpeg_image_at(buf: bytes, i: int):
    """(end offset, (width, height)) of the complete JPEG image that starts at
    buf[i] (its SOI), or None when it is not one: the marker chain walked
    like _jpeg_main_eoi_end, the size from its frame header."""
    got = _jpeg_walk(buf, i)
    return None if got is None else (got[0], got[1])


def _jpeg_walk(buf: bytes, i: int):
    """(end offset, (width, height), [(marker, payload)]) of the complete JPEG
    image that starts at buf[i] (its SOI), or None when it is not one. The
    list holds EVERY segment of the image up to its EOI -- the header and the
    ones between the scans of a progressive JPEG (round 116, checker M-2: a
    COM or an APPn may come before any scan, T.81 B.2.1) -- the SOS headers
    included, the entropy-coded data and the restart markers not."""
    n = len(buf)
    if buf[i:i + 2] != b"\xff\xd8":
        return None
    i += 2
    size = None
    segs = []
    while True:
        while i < n and buf[i] == 0xFF:
            i += 1
        if i >= n or buf[i - 1] != 0xFF:
            return None
        marker = buf[i]
        i += 1
        if marker == 0xD9:
            return (i, size, segs) if size else None
        if marker == 0x01 or 0xD0 <= marker <= 0xD7:
            continue
        if i + 2 > n:
            return None
        seglen = (buf[i] << 8) | buf[i + 1]
        if seglen < 2 or i + seglen > n:
            return None
        if marker in _JPEG_SOF_MARKERS and seglen >= 7 and size is None:
            size = ((buf[i + 5] << 8) | buf[i + 6], (buf[i + 3] << 8) | buf[i + 4])
        segs.append((marker, buf[i + 2:i + seglen]))
        i += seglen
        if marker != 0xDA:
            continue
        while True:                          # entropy-coded data
            j = buf.find(b"\xff", i)
            if j < 0 or j + 1 >= n:
                return None
            nxt = buf[j + 1]
            if nxt == 0x00 or 0xD0 <= nxt <= 0xD7:
                i = j + 2
                continue
            if nxt == 0xFF:
                i = j + 1
                continue
            i = j
            break


def _tail_is_jpeg_previews(tail: bytes, head: bytes = b"", main_size=None) -> bool:
    """Is what follows the picture only complete JPEG images -- a camera's
    previews without an MPF index (an Olympus writes a 9 KB one)? Copies of
    the picture, by the owner's call, like an MPO's: not a reason to keep.
    Round 116 (U-09): only when the XMP of the picture (`head`) announces no
    item of a container (a depth map, a gain map: _XMP_CONTAINER_MARKS) and
    every image is smaller than the main one (`main_size`, width x height)
    on both sides; padding between them is allowed. A main size that is not
    known proves nothing: not previews."""
    if main_size is None or any(m in head for m in _XMP_CONTAINER_MARKS):
        return False
    i, n, found = 0, len(tail), 0
    while True:
        while i < n and tail[i] in b"\x00\xff\r\n\t ":
            if tail[i] == 0xFF and tail[i + 1:i + 2] == b"\xd8":
                break
            i += 1
        if i >= n:
            return found > 0
        got = _jpeg_image_at(tail, i)
        if got is None:
            return False
        i, (w, h) = got
        if not (w < main_size[0] and h < main_size[1]):
            return False
        found += 1


# MPF (CIPA DC-007) image types: the "Large Thumbnail" ones are previews of
# the picture; the rest -- a panorama's frames, a stereo pair, a multi-angle
# series, the "baseline MP primary" and an undefined type (a gain map, a
# depth map) -- is content (round 116, U-09).
_MPF_PREVIEW_TYPES = frozenset({0x010001, 0x010002})
_MPF_TYPE_NAMES = {0x010001: "Large Thumbnail (VGA)", 0x010002: "Large Thumbnail (full HD)",
                   0x020001: "Multi-Frame Panorama", 0x020002: "Multi-Frame Disparity",
                   0x020003: "Multi-Frame Multi-Angle", 0x030000: "Baseline MP Primary",
                   0x000000: "undefined"}


def _mpf_type_name(t: int) -> str:
    return _MPF_TYPE_NAMES.get(t, f"type 0x{t:06X}")


def _mpf_image_types(payload: bytes) -> list:
    """The image types (attribute & 0xFFFFFF) of the MP entries of an APP2
    "MPF" segment's index, in order, the first being the picture itself.
    Raises ValueError when the index cannot be read whole: no entry list, an
    entry list cut short, a count that does not match (round 116: a
    malformed MPF index is content, never "previews")."""
    return [t for t, _size, _off in _mpf_entries(payload)]


def _mpf_entries(payload: bytes) -> list:
    """[(type, size, offset)] of the MP entries of an APP2 "MPF" segment (the
    offset counted from the byte-order mark after the "MPF" signature, 0 for
    the picture itself).
    Raises ValueError like _mpf_image_types."""
    if not payload.startswith(b"MPF\x00") or len(payload) < 12:
        raise ValueError("no MPF header")
    t = payload[4:]
    bo = {b"II": "<", b"MM": ">"}.get(t[:2])
    if bo is None or struct.unpack(bo + "H", t[2:4])[0] != 42:
        raise ValueError("not a TIFF-style header")
    ifd = struct.unpack(bo + "I", t[4:8])[0]
    if ifd + 2 > len(t):
        raise ValueError("the index lies outside the segment")
    count = struct.unpack(bo + "H", t[ifd:ifd + 2])[0]
    entries, number = None, None
    for k in range(count):
        e = ifd + 2 + 12 * k
        if e + 12 > len(t):
            raise ValueError("the index is cut short")
        tag, typ, cnt = struct.unpack(bo + "HHI", t[e:e + 8])
        if tag == 0xB001:
            number = struct.unpack(bo + "I", t[e + 8:e + 12])[0]
        elif tag == 0xB002:
            off = struct.unpack(bo + "I", t[e + 8:e + 12])[0]
            if cnt % 16 or off + cnt > len(t) or cnt == 0:
                raise ValueError("the MP entry list does not fit")
            entries = []
            for j in range(cnt // 16):
                attr, isize, ioff = struct.unpack(bo + "III", t[off + 16 * j:off + 16 * j + 12])
                entries.append((attr & 0xFFFFFF, isize, ioff))
    if entries is None:
        raise ValueError("no MP entry list")
    if number is not None and number != len(entries):
        raise ValueError(f"it names {number} images and lists {len(entries)}")
    return entries


# Round 116 (U-08, the owner's decision D-3): what a pixel re-encode of a JPEG
# (--force-convert --from-jpeg above distance 0) does with each segment of its
# header, in ONE table. (marker, signature the payload starts with, class,
# name). Classes: "carried" (the JXL holds it: the EXIF and the XMP copied by
# _copy_metadata, the profile by cjxl, the IPTC by _iptc_fill_into_xmp),
# "structure" (of the JPEG format itself), "preview" (a smaller copy of the
# picture), "ducky" (the owner's decision D-3: Photoshop Save for Web's
# "Ducky" APP12 is ignored when it holds its Quality setting and nothing else,
# _ducky_quality_only; a Ducky with a Comment, a Copyright, another record or
# other bytes, and any other APP12, is left out) and "left_out". A segment
# the table does not know is left out:
# said per file, and the JPEG is kept (_segments_keep_reason). "mpf" and
# "irb" are judged by what they hold (_mpf_image_types, _irb_resources).
# The lossless transcode (jbrd) keeps every byte and is never judged here.
_JPEG_SEGMENT_POLICY = (
    (0xE0, b"JFIF\x00", "structure", "APP0 JFIF"),
    (0xE0, b"JFXX\x00", "preview", "APP0 JFXX thumbnail"),
    (0xE1, b"Exif\x00\x00", "carried", "APP1 Exif"),
    (0xE1, b"http://ns.adobe.com/xap/1.0/\x00", "carried", "APP1 XMP"),
    (0xE1, b"http://ns.adobe.com/xmp/extension/\x00", "carried", "APP1 extended XMP"),
    (0xE1, b"FLIR\x00", "left_out", "APP1 FLIR thermal data"),
    (0xE2, b"ICC_PROFILE\x00", "carried", "APP2 ICC profile"),
    (0xE2, b"MPF\x00", "mpf", "APP2 MPF index"),
    (0xE2, b"FPXR\x00", "left_out", "APP2 FlashPix data"),
    (0xE2, b"urn:iso:std:iso:ts:21496:-1", "left_out", "APP2 ISO 21496-1 gain map version"),
    (0xE6, b"GoPro", "left_out", "APP6 GoPro data"),
    (0xEB, b"JP", "left_out", "APP11 JUMBF (C2PA or other)"),
    (0xEC, b"Ducky", "ducky", "APP12 Ducky (Photoshop Save for Web)"),
    (0xED, b"Photoshop 3.0\x00", "irb", "APP13 Photoshop resources"),
    (0xEE, b"Adobe", "structure", "APP14 Adobe"),
)
# The markers of the coded image itself: tables, frame headers, restart
# interval (ITU T.81 B.1.1.3, B.2, B.5): structure, whatever they hold.
_JPEG_STRUCTURE_MARKERS = (frozenset(range(0xC0, 0xD0))
                           | frozenset({0xDA, 0xDB, 0xDC, 0xDD, 0xDE, 0xDF})
                           | frozenset({0x01}) | frozenset(range(0xD0, 0xD8)))
# The resources of an APP13 "Photoshop 3.0" block a pixel re-encode keeps or
# does not need: the IPTC record (copied into the XMP), its digest (an MD5 of
# that record) and the thumbnails (previews). Any other resource -- the
# resolution and print settings, saved paths, slices, a caption digest -- is
# left out.
_IRB_POLICY = {0x0404: "carried", 0x0425: "structure", 0x0409: "preview", 0x040C: "preview"}
# The owner's decision D-3 (round 116, checker round): the resolution
# resource (0x03ED, ResolutionInfo) says what the EXIF says, so it is carried
# when it is the only resource left out AND its X/Y resolution and unit are
# the EXIF XResolution/YResolution/ResolutionUnit of the same JPEG (the EXIF
# the JXL takes) -- _resolution_info_matches. Otherwise, or when either cannot
# be read, it is left out.
_IRB_RESOLUTION_INFO = 0x03ED
# A COM or APP11 segment with nothing in it is not content (D-3): its payload
# (the bytes after the 2-byte length) is empty or holds at most
# _EMPTY_SEGMENT_MAX NUL bytes (a Pixel 7a writes an APP11 of two NULs). One
# byte of anything else, whitespace included, or more NULs, is content
# (re-check R-4).
_EMPTY_SEGMENT_MARKERS = frozenset({0xFE, 0xEB})
_EMPTY_SEGMENT_MAX = 4


def _ducky_quality_only(payload: bytes) -> bool:
    """Is an APP12 "Ducky" segment (Photoshop Save for Web) its Quality setting
    and nothing else (D-3, re-check R-1)? Its records are a 2-byte tag, a
    2-byte length and the data, ended by tag 0: exactly "Ducky", the Quality
    record (tag 1, length 4), the end tag, and no byte after it."""
    return (len(payload) == 15 and payload[:5] == b"Ducky"
            and payload[5:9] == b"\x00\x01\x00\x04" and payload[13:15] == b"\x00\x00")


def _exif_ifd0_resolution(exif_payload: bytes):
    """(XResolution, YResolution, ResolutionUnit) of IFD0 of an APP1 Exif
    payload (after "Exif\\0\\0"), or None when it cannot be read or has no
    X/Y resolution. A missing ResolutionUnit is 2 (inch), TIFF 6.0's default."""
    try:
        t = exif_payload
        bo = {b"II": "<", b"MM": ">"}.get(t[:2])
        if bo is None:
            return None
        off = struct.unpack(bo + "I", t[4:8])[0]
        (n,) = struct.unpack(bo + "H", t[off:off + 2])
        vals = {}
        for k in range(n):
            e = off + 2 + 12 * k
            tag, typ, cnt = struct.unpack(bo + "HHI", t[e:e + 8])
            if tag in (0x011A, 0x011B) and typ == 5 and cnt == 1:
                (at,) = struct.unpack(bo + "I", t[e + 8:e + 12])
                num, den = struct.unpack(bo + "II", t[at:at + 8])
                if den == 0:
                    return None
                vals[tag] = num / den
            elif tag == 0x0128 and typ == 3 and cnt == 1:
                vals[tag] = struct.unpack(bo + "H", t[e + 8:e + 10])[0]
        if 0x011A not in vals or 0x011B not in vals:
            return None
        return vals[0x011A], vals[0x011B], vals.get(0x0128, 2)
    except (struct.error, IndexError):
        return None


def _irb_name_empty(data: bytes, rid: int) -> bool:
    """Do the records `rid` of a Photoshop resource block all have an empty
    name (re-check R-3: a name is text the JXL does not carry)? False when
    the block cannot be walked to them."""
    pos, seen = 0, False
    while pos + 12 <= len(data) and data[pos:pos + 4] == b"8BIM":
        this = struct.unpack(">H", data[pos + 4:pos + 6])[0]
        name_len = data[pos + 6]
        if this == rid:
            if name_len:
                return False
            seen = True
        pos += 6 + 1 + name_len + ((name_len + 1) % 2)
        if pos + 4 > len(data):
            return False
        size = struct.unpack(">I", data[pos:pos + 4])[0]
        pos += 4 + size + (size % 2)
    return seen


def _resolution_info_matches(res_info: bytes, exif_payload) -> bool:
    """Does a Photoshop ResolutionInfo resource (0x03ED: hRes 16.16 fixed,
    hResUnit, widthUnit, vRes, vResUnit, heightUnit; the resolution in pixels
    per inch, the unit 1 = inch, 2 = cm) say exactly what the EXIF says (D-3)?
    The resource is exactly 16 bytes (re-check R-3: nothing after it), its
    four units are the EXIF's (inch = 2, cm = 3; the width and height display
    units too) and each resolution the EXIF's in pixels per inch, within 0.01.
    Anything unreadable is False."""
    if exif_payload is None or len(res_info) != 16:
        return False
    exif = _exif_ifd0_resolution(exif_payload)
    if exif is None:
        return False
    h, hu, wu, v, vu, hgu = struct.unpack(">IHHIHH", res_info)
    unit = {2: 1, 3: 2}.get(exif[2])
    if unit is None or not hu == vu == wu == hgu == unit:
        return False
    per_inch = 2.54 if exif[2] == 3 else 1.0
    return (abs(h / 65536 - exif[0] * per_inch) <= 0.01
            and abs(v / 65536 - exif[1] * per_inch) <= 0.01)


def _jpeg_segment_class(marker: int, payload: bytes):
    """(class, name) of one header segment of a JPEG, by _JPEG_SEGMENT_POLICY;
    what the table does not know is ("left_out", its marker and signature)."""
    if marker in _JPEG_STRUCTURE_MARKERS:
        return "structure", f"0x{marker:02X}"
    if (marker in _EMPTY_SEGMENT_MARKERS and len(payload) <= _EMPTY_SEGMENT_MAX
            and not payload.strip(b"\x00")):
        return "empty", "COM comment" if marker == 0xFE else "APP11"
    for m, sig, cls, name in _JPEG_SEGMENT_POLICY:
        if marker == m and payload.startswith(sig):
            if cls == "ducky":
                return ("ignored" if _ducky_quality_only(payload) else "left_out"), name
            return cls, name
    if marker == 0xFE:
        return "left_out", "COM comment"
    label = f"APP{marker - 0xE0}" if 0xE0 <= marker <= 0xEF else f"marker 0x{marker:02X}"
    sig = payload[:24].split(b"\x00")[0]
    sig = "".join(chr(c) if 32 <= c < 127 else "." for c in sig[:16])
    return "left_out", f"{label} '{sig}'" if sig else label


def _jpeg_left_out(src_path: Path) -> list:
    """What the header of a JPEG holds that a pixel re-encode does not carry
    (round 116, U-08), in words, one item per kind: "COM comment (37 bytes)",
    "APP11 JUMBF (C2PA or other) (51,204 bytes)", "APP13 Photoshop resources
    other than IPTC (0x03ED, 0x0BB7)", "APP2 MPF index of other images
    (Multi-Frame Disparity)". [] when everything is carried, structure or a
    preview. Every segment of the main image counts, the ones between the
    scans of a progressive JPEG too (checker M-2). Raises OSError/
    RuntimeError/struct.error when the image cannot be walked to its EOI:
    the caller keeps the JPEG."""
    data = Path(src_path).read_bytes()
    walked = _jpeg_walk(data, 0)
    if walked is None:
        raise RuntimeError("its main image could not be read to its end")
    segs = walked[2]
    found = {}
    for marker, payload in segs:
        cls, name = _jpeg_segment_class(marker, payload)
        if cls == "mpf":
            try:
                types = _mpf_image_types(payload)
            except ValueError as e:
                found.setdefault(f"APP2 MPF index that could not be read ({e})", 0)
                continue
            others = [t for t in types[1:] if t not in _MPF_PREVIEW_TYPES]
            if others:
                kinds = ", ".join(dict.fromkeys(_mpf_type_name(t) for t in others))
                found.setdefault(f"APP2 MPF index of other images ({kinds})", 0)
            continue
        if cls == "irb":
            recs, end = _irb_resources(payload[len(b"Photoshop 3.0\x00"):], with_end=True)
            rest = payload[len(b"Photoshop 3.0\x00") + end:]
            ids = [rid for rid, _p in recs if rid not in _IRB_POLICY]
            if ids and set(ids) == {_IRB_RESOLUTION_INFO} and len(ids) == 1:
                exif = next((p[6:] for m, p in segs
                             if m == 0xE1 and p.startswith(b"Exif\x00\x00")), None)
                res = next(p for rid, p in recs if rid == _IRB_RESOLUTION_INFO)
                if (_irb_name_empty(payload[len(b"Photoshop 3.0\x00"):], _IRB_RESOLUTION_INFO)
                        and _resolution_info_matches(res, exif)):
                    ids = []
            if ids:
                key = "APP13 Photoshop resources other than IPTC ({})".format(
                    ", ".join(f"0x{r:04X}" for r in dict.fromkeys(ids)))
                found.setdefault(key, 0)
            if rest.strip(b"\x00"):
                found.setdefault("APP13 Photoshop block that could not be read whole", 0)
            continue
        if cls == "left_out":
            found[name] = found.get(name, 0) + len(payload)
    return [f"{k} ({v:,} bytes)" if v else k for k, v in found.items()]


def _segments_keep_reason(src_path: Path, final_file: Path):
    """_gain_map_keep_reason's sibling (round 116, U-08): a JPEG converted to
    a JXL without a jbrd box (a pixel re-encode) is not deleted when its
    header holds a segment that JXL does not carry (_jpeg_left_out). A JPEG
    that cannot be read for the check is kept too. Told by its content."""
    if final_file is None or final_file.suffix.lower() != ".jxl":
        return None
    try:
        if not _is_jpeg_file(src_path):
            return None
    except OSError:
        return "KEEP (could not read the source to tell whether it is a JPEG)"
    _jb = _jbrd_box_state(final_file)
    if _jb is None:
        return ("KEEP (the JXL could not be read to tell whether it is a lossless "
                "archive of the whole JPEG)")
    if _jb:
        return None
    try:
        what = _jpeg_left_out(src_path)
    except (OSError, RuntimeError, struct.error, IndexError) as e:
        return f"KEEP (could not read the JPEG's segments to tell what this JXL leaves out: {e})"
    if what:
        return (f"KEEP (the JPEG holds {'; '.join(what)}, which this JXL does not -- "
                f"{_whole_jpeg_hint(src_path)})")
    return None


# Round 116 (U-16) and round 123 (the owner's decision D-4): what a PNG ->
# JXL encode does with each chunk of the PNG, in ONE table, like
# _JPEG_SEGMENT_POLICY. "structure": the image itself, its palette,
# transparency and animation (cjxl writes an animated JXL), and Apple's iDOT
# (where the IDAT chunks start, for a parallel decode: it describes the image
# data, nothing more). "carried": the profile (iCCP: the JXL's own colour
# encoding, and the jxlphoto-iccprofile token when cjxl turned it into an
# enum) and the EXIF (eXIf) _copy_metadata copies. "colour": the colour
# description cjxl turns into the JXL's colour encoding (cICP, sRGB, gAMA,
# cHRM) -- carried that way AND as a token of its bytes, so an export puts
# back exactly the chunks the PNG had (djxl writes sRGB + gAMA + cHRM, or a
# profile of its own, for the same encoding). "token": the chunks a JXL has
# no place for (pHYs, tIME, sBIT -- the JXL also keeps it as its bit depth --,
# bKGD), carried as `jxlphoto-pngchunk:<type>:<base64>` up to
# _PNG_TOKEN_BUDGET bytes of chunk data in all, in file order. A text chunk
# is judged by its keyword (_PNG_TEXT_POLICY: the EXIF and XMP ExifTool
# copies are "carried", every other keyword a "token"). Anything else -- an
# unknown or private chunk, hIST, sPLT, oFFs, pCAL, sCAL, a token past the
# budget, data after IEND -- is left out: said per file, and the PNG is kept.
_PNG_CHUNK_POLICY = {
    b"IHDR": "structure", b"PLTE": "structure", b"IDAT": "structure",
    b"IEND": "structure", b"tRNS": "structure", b"acTL": "structure",
    b"fcTL": "structure", b"fdAT": "structure", b"iDOT": "structure",
    b"iCCP": "carried", b"eXIf": "carried",
    b"cICP": "colour", b"sRGB": "colour", b"gAMA": "colour", b"cHRM": "colour",
    b"pHYs": "token", b"tIME": "token", b"sBIT": "token", b"bKGD": "token",
    b"tEXt": "text", b"zTXt": "text", b"iTXt": "text",
}
# The text chunks ExifTool reads as EXIF or XMP (copied into the JXL by
# _copy_metadata); any other keyword (Title, Author, Software, Comment, an
# IPTC or Photoshop profile) is a token.
_PNG_TEXT_POLICY = {b"XML:com.adobe.xmp": "carried", b"Raw profile type exif": "carried",
                    b"Raw profile type APP1": "carried", b"Raw profile type xmp": "carried"}
# Round 123 (D-4): at most this many bytes of chunk data ride as tokens (the
# colour chunks, 41 bytes at most, are not counted); a chunk that does not fit
# is left out (the PNG is kept, as before).
_PNG_TOKEN_BUDGET = 4096
PNGCHUNK_PREFIX = _common.PNGCHUNK_PREFIX
PNGCHUNKS_PREFIX = _common.PNGCHUNKS_PREFIX
_PNG_CHUNK_TOKEN_PREFIXES = (PNGCHUNK_PREFIX, PNGCHUNKS_PREFIX)
_PNG_COLOUR_TYPES = ("iCCP", "sRGB", "gAMA", "cHRM", "cICP")
# The sBIT bytes of each PNG colour type (PNG 1.2, 11.3.3.4).
_SBIT_LENGTH = {0: 1, 2: 3, 3: 3, 4: 2, 6: 4}


def _png_chunk_plan(src_path: Path) -> tuple:
    """Round 123 (U-16): (tokens, layout, left_out) of a PNG -- tokens the
    [(type, data)] its JXL carries as `jxlphoto-pngchunk` (file order: the
    colour chunks, then the tokens that fit _PNG_TOKEN_BUDGET), layout the
    `jxlphoto-pngchunks` value ("d<bits>c<colour type>:<type>,...", every
    chunk type in file order, a run of IDAT once), left_out what nothing
    carries, in words ("pHYs (9 bytes)", "tEXt 'Software' (25 bytes)").
    Raises OSError/RuntimeError/struct.error when the chunks cannot be
    walked: the caller keeps the PNG."""
    tokens, types, found = [], [], {}
    budget = _PNG_TOKEN_BUDGET
    ihdr = None
    with open(src_path, "rb") as f:
        if f.read(8) != _PNG_SIGNATURE:
            raise RuntimeError("not a PNG")
        while True:
            head = f.read(8)
            if len(head) < 8:
                raise RuntimeError("the PNG ends before its IEND chunk")
            size, kind = struct.unpack(">I4s", head)
            cls = _PNG_CHUNK_POLICY.get(kind, "left_out")
            name = kind.decode("latin-1")
            if not (name == "IDAT" and types and types[-1] == "IDAT"):
                types.append(name)
            data = None
            if cls in ("colour", "token", "text") or kind == b"IHDR":
                data = f.read(size)
                if len(data) < size:
                    raise RuntimeError("the PNG ends inside a chunk")
            else:
                f.seek(size, 1)
            if len(f.read(4)) < 4:
                raise RuntimeError("the PNG ends inside a chunk")
            label = name
            if kind == b"IHDR":
                if size < 13:
                    raise RuntimeError("an IHDR chunk too short")
                ihdr = (data[8], data[9])
            if cls == "text":
                key = data.split(b"\x00")[0]
                cls = "carried" if key in _PNG_TEXT_POLICY else "token"
                label = f"{name} '{key[:79].decode('latin-1', 'replace')}'"
            if cls == "colour":
                tokens.append((name, data))
            elif cls == "token":
                if size <= budget:
                    tokens.append((name, data))
                    budget -= size
                else:
                    found[label + " (past what the JXL carries)"] = (
                        found.get(label + " (past what the JXL carries)", 0) + size)
            elif cls == "left_out":
                found[label] = found.get(label, 0) + size
            if kind == b"IEND":
                break
        # Round 116 (checker N-4): data after IEND is no part of the image;
        # nothing carries it.
        after = f.read()
        if after.strip(b"\x00"):
            found["data after IEND"] = len(after)
    if ihdr is None:
        raise RuntimeError("no IHDR chunk")
    layout = f"d{ihdr[0]}c{ihdr[1]}:" + ",".join(types)
    return tokens, layout, [f"{k} ({v:,} bytes)" for k, v in found.items()]


def _png_left_out(src_path: Path) -> list:
    """What a PNG holds that its pixel encode does not carry (round 116,
    U-16; round 123: what no token carries either), in words, one item per
    kind: "hIST (12 bytes)", "tEXt 'Comment' (9,000 bytes) (past what the
    JXL carries)". [] when everything is carried, a token or structure.
    Raises OSError/RuntimeError/struct.error when the chunks cannot be
    walked: the caller keeps the PNG."""
    return _png_chunk_plan(src_path)[2]


def _png_turn_known(src_path, jxl_path=None) -> bool:
    """Does every orNT chunk of this PNG (one byte, ImageMagick's own: the
    EXIF orientation number of the picture) say the turn its JXL says already?
    Then its loss is no loss: a line in the log, nothing on the run's list.
    Without `jxl_path` (a dry run) the PNG's EXIF orientation is asked, which
    cjxl puts into the JXL. Any doubt -- another turn, another length, a file
    that cannot be read -- is False: it is said. For what is REPORTED only: the
    gates ask _png_left_out."""
    try:
        said = [data for kind, data in _png_chunks_read(Path(src_path)) if kind == "orNT"]
        if not said:
            return False
        if jxl_path is not None:
            turn = _header_orientation(jxl_path)
        else:
            order, dirs = _common._exif_dirs(str(src_path), g=_G)
            tag = dirs["IFD0"].get(0x0112)
            turn = 1 if tag is None else struct.unpack(order + "H", tag.value)[0]
        return turn in range(1, 9) and all(d == bytes([turn]) for d in said)
    except Exception:
        return False


def _png_chunk_token_lines(src_path: Path, skind: str) -> list:
    """Round 123 (U-16): the dc:Relation lines carrying a PNG source's chunks
    (_png_chunk_plan) into its JXL; [] for any other source, or a PNG whose
    chunks cannot be walked (its keep reason keeps it, its note says so)."""
    if skind != "png":
        return []
    try:
        tokens, layout, _left = _png_chunk_plan(src_path)
    except (OSError, RuntimeError, struct.error):
        return []
    return (["-XMP-dc:Relation+=" + PNGCHUNKS_PREFIX + layout]
            + ["-XMP-dc:Relation+=" + PNGCHUNK_PREFIX + t + ":"
               + base64.b64encode(d).decode("ascii") for t, d in tokens])


def _png_chunk_tokens_of(relation) -> tuple:
    """((bits, colour type, [types]) or None, [(type, data)]) from a JXL's
    dc:Relation tokens; (None, []) for a JXL that did not come from a PNG.
    A token that does not parse raises ValueError (cannot tell)."""
    layout, chunks = None, []
    for t in relation or ():
        t = str(t).strip()
        if t.startswith(PNGCHUNKS_PREFIX):
            head, _, rest = t[len(PNGCHUNKS_PREFIX):].partition(":")
            m = re.fullmatch(r"d(\d+)c(\d+)", head)
            if not m or not rest:
                raise ValueError(f"a {PNGCHUNKS_PREFIX} token that does not parse")
            layout = (int(m.group(1)), int(m.group(2)), rest.split(","))
        elif t.startswith(PNGCHUNK_PREFIX):
            kind, sep, b64 = t[len(PNGCHUNK_PREFIX):].partition(":")
            if not sep or len(kind) != 4:
                raise ValueError(f"a {PNGCHUNK_PREFIX} token that does not parse")
            chunks.append((kind, base64.b64decode(b64, validate=True)))
    return layout, chunks


def _png_chunks_read(path: Path) -> list:
    """[(type, data)] of a PNG's chunks (IDAT data left out: b"")."""
    out = []
    with open(path, "rb") as f:
        if f.read(8) != _PNG_SIGNATURE:
            raise RuntimeError(f"not a PNG: {Path(path).name}")
        while True:
            head = f.read(8)
            if len(head) < 8:
                raise RuntimeError("the PNG ends before its IEND chunk")
            size, kind = struct.unpack(">I4s", head)
            name = kind.decode("latin-1")
            if name in ("IDAT", "fdAT"):
                f.seek(size + 4, 1)
                out.append((name, b""))
            else:
                data = f.read(size)
                f.read(4)
                out.append((name, data))
            if name == "IEND":
                break
    return out


def _png_restore_plan(relation, jxl_path: Path, export_ihdr) -> tuple:
    """Round 123 (U-16): what a faithful PNG export of `jxl_path` puts back
    of its PNG's chunks -- (wanted [(type, data)], colour_fixed, not_back
    [(type, why)]): wanted the chunks the export must hold; colour_fixed
    True when the colour chunks are the PNG's own (the export's other colour
    chunks go); not_back the ones that cannot apply to this export. (None,
    False, []) for a JXL that did not come from a PNG. Raises ValueError for
    tokens that do not parse."""
    layout, chunks = _png_chunk_tokens_of(relation)
    if layout is None:
        return None, False, []
    bits, ctype, types = layout
    e_bits, e_ctype = export_ihdr
    toks = [str(t).strip() for t in relation or ()]
    derived = any(t.startswith(DERIVED_XMP_PREFIX) for t in toks)
    has_icc_token = any(t.startswith(ICC_PROFILE_PREFIX) for t in toks)
    fields = _header_fields(jxl_path) or {}
    jxl_icc = fields.get("icc")
    # The colour chunks are the PNG's only while the JXL's colour is what the
    # PNG described: no derivative, and a profile exactly when the PNG had one.
    colour_fixed = (not derived and jxl_icc is not None
                    and ("iCCP" in types) == bool(jxl_icc or has_icc_token))
    wanted, not_back = [], []
    for kind, data in chunks:
        if kind in _PNG_COLOUR_TYPES:
            if colour_fixed:
                wanted.append((kind, data))
            else:
                not_back.append((kind, "the JXL's colour is not the PNG's own description"))
            continue
        if kind == "sBIT":
            if (_SBIT_LENGTH.get(e_ctype) != len(data)
                    or not all(1 <= b <= (8 if e_ctype == 3 else e_bits) for b in data)):
                not_back.append((kind, f"it does not fit a {e_bits}-bit colour type "
                                       f"{e_ctype} PNG"))
                continue
        elif kind == "bKGD":
            if (e_bits, e_ctype) != (bits, ctype) or ctype == 3:
                not_back.append((kind, f"it names a colour of the {bits}-bit colour type "
                                       f"{ctype} PNG, not of this export"))
                continue
        wanted.append((kind, data))
    return wanted, colour_fixed, not_back


def _restore_png_chunks(jxl_path: Path, png_path: Path) -> None:
    """Round 123 (U-16): put back into a faithful PNG export of a JXL made
    from a PNG the chunks its tokens carry, and -- when the colour is still
    the PNG's own -- take out the colour chunks djxl wrote that the PNG did
    not have (sRGB/gAMA/cHRM, or a profile djxl made for the encoding). The
    pixels are untouched; streamed through a temp beside the file and
    os.replace. Run before _copy_metadata (ExifTool keeps these chunks).
    Raises (the file's error) when the tokens cannot be read or applied."""
    # Read in Python first: a JXL whose plain XMP box does not name the
    # token costs no ExifTool run (None = only ExifTool can tell).
    if _xmp_box_mentions(jxl_path, PNGCHUNKS_PREFIX.encode("ascii")) is False:
        return
    _creator, relation = _read_creator_and_relation(jxl_path)
    if not any(str(t).startswith(PNGCHUNKS_PREFIX) for t in relation):
        return
    chunks = _png_chunks_read(png_path)
    if not chunks or chunks[0][0] != "IHDR" or len(chunks[0][1]) < 13:
        raise RuntimeError("the export has no IHDR chunk")
    ihdr = chunks[0][1]
    wanted, colour_fixed, not_back = _png_restore_plan(relation, jxl_path,
                                                       (ihdr[8], ihdr[9]))
    if wanted is None:
        return
    _layout, _c = _png_chunk_tokens_of(relation)
    src_types = _layout[2]
    have = [(k, d) for k, d in chunks]
    drop = set()
    if colour_fixed:
        keep_colour = {(k, d) for k, d in wanted if k in _PNG_COLOUR_TYPES}
        for i, (k, d) in enumerate(have):
            if k in _PNG_COLOUR_TYPES and (k, d) not in keep_colour:
                if k == "iCCP" and "iCCP" in src_types:
                    continue            # the PNG's own profile, put back already
                drop.add(i)
    missing_before, missing_after = [], []
    idat_at = src_types.index("IDAT") if "IDAT" in src_types else len(src_types)
    seen = {}
    for k, d in wanted:
        if (k, d) in have and not any(have[i] == (k, d) for i in drop):
            continue
        n = seen.get(k, 0)
        seen[k] = n + 1
        # Where it stood in the PNG: before or after the image data.
        where = [j for j, t in enumerate(src_types) if t == k]
        pos = where[min(n, len(where) - 1)] if where else 0
        (missing_before if pos < idat_at or k in _PNG_COLOUR_TYPES
         else missing_after).append((k, d))
    if not drop and not missing_before and not missing_after:
        if not_back:
            logger.info(f"  >PNG chunks not put back | {png_path.name} | "
                        + "; ".join(f"{k}: {why}" for k, why in not_back))
        return
    tmp = png_path.with_name(f".{uuid.uuid4().hex[:8]}.pngchunks.tmp")
    try:
        with open(png_path, "rb") as fin, open(tmp, "wb") as fout:
            fout.write(fin.read(8))
            i = 0
            colour_put = False
            idat_seen = False
            while True:
                head = fin.read(8)
                size, kind = struct.unpack(">I4s", head)
                body = fin.read(size + 4)
                name = kind.decode("latin-1")
                if name == "IDAT" and not idat_seen:
                    idat_seen = True
                    for k, d in missing_before:
                        if k not in _PNG_COLOUR_TYPES:
                            fout.write(_png_chunk(k.encode("latin-1"), d))
                if name == "IEND":
                    for k, d in missing_after:
                        fout.write(_png_chunk(k.encode("latin-1"), d))
                if i not in drop:
                    fout.write(head + body)
                if name == "IHDR" and not colour_put:
                    colour_put = True
                    for k, d in missing_before:
                        if k in _PNG_COLOUR_TYPES:
                            fout.write(_png_chunk(k.encode("latin-1"), d))
                i += 1
                if name == "IEND":
                    break
        os.replace(tmp, png_path)
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
    logger.debug(f"  >PNG chunks put back | {png_path.name} | "
                 + ", ".join(k for k, _d in missing_before + missing_after)
                 + (" | colour chunks as the PNG had them" if colour_fixed else ""))
    if not_back:
        logger.info(f"  >PNG chunks not put back | {png_path.name} | "
                    + "; ".join(f"{k}: {why}" for k, why in not_back))


def _png_chunk_round_trip_problems(relation, jxl_path: Path, png_path: Path) -> list:
    """Round 123 (U-16): [(key, kind, detail)] -- the chunks a PNG export of
    `jxl_path` lacks of what its tokens carry ("lost": not there, or not
    put back for this export), and the colour chunks it holds that its PNG
    did not ("added"). [] for a JXL that did not come from a PNG. Read by
    the metadata verifier (jxl->png) and the 16-bit PNG export's delete
    gate. Raises (cannot tell) when either side cannot be read."""
    if not any(str(t).strip().startswith(PNGCHUNKS_PREFIX) for t in relation or ()):
        return []
    chunks = _png_chunks_read(png_path)
    ihdr = chunks[0][1]
    wanted, colour_fixed, not_back = _png_restore_plan(relation, jxl_path,
                                                       (ihdr[8], ihdr[9]))
    if wanted is None:
        return []
    out = []
    have = list(chunks)
    for k, d in wanted:
        if (k, d) in have:
            have.remove((k, d))
        else:
            out.append((k, "lost", f"{len(d)} bytes"))
    for k, why in not_back:
        out.append((k, "lost", why))
    if colour_fixed:
        src_types = _png_chunk_tokens_of(relation)[0][2]
        for k, d in have:
            if k in _PNG_COLOUR_TYPES and not (k == "iCCP" and "iCCP" in src_types):
                out.append((k, "added", f"{len(d)} bytes"))
    return out


def _png_chunks_keep_reason(src_path: Path, final_file: Path):
    """Round 116 (U-16): why a PNG encoded to a JXL must not be deleted
    because of chunks the JXL does not carry (_png_left_out), or None. Every
    PNG -> JXL is a pixel encode (no PNG makes a jbrd box). Told by content:
    a JPEG named .png is the JPEG checks' to judge. A PNG that cannot be read
    for the check is kept."""
    if final_file is None or final_file.suffix.lower() != ".jxl":
        return None
    if src_path.suffix.lower() in JXL_EXTS:
        return None
    try:
        with open(src_path, "rb") as f:
            if f.read(8) != _PNG_SIGNATURE:
                return None
    except OSError:
        return "KEEP (could not read the source to tell whether it is a PNG)"
    try:
        what = _png_left_out(src_path)
    except (OSError, RuntimeError, struct.error) as e:
        return f"KEEP (could not read the PNG's chunks to tell what this JXL leaves out: {e})"
    if what:
        return (f"KEEP (the PNG holds {'; '.join(what)}, which this JXL does not -- the "
                f"PNG stays)")
    return None


def _leftout_slug(item) -> str:
    """The short words of a left-out item for its jxlphoto-leftout mark: the
    text before its first '(' or ':' ("COM comment (36 bytes)" -> com-comment)."""
    return re.split(r"[(:;,]", str(item), maxsplit=1)[0].strip() or "content"


def _converted_leftout(src_path: Path) -> list:
    """Round 126: [(kind, what)] of what a pixel encode of this JPEG or PNG
    does not carry into its JXL -- kind "picture" (an HDR gain map, the data
    after the picture: a Motion Photo's video, more images) or "metadata"
    (header segments, PNG chunks) -- for the jxlphoto-leftout mark and the
    run's list. The same readers as _note_jpeg_left_out and
    _note_png_chunks_left_out; a read that fails gives nothing here (the
    notes say it, and the gates keep such a source)."""
    out = []
    try:
        is_jpeg = _is_jpeg_file(src_path)
    except OSError:
        return out
    if is_jpeg:
        try:
            gm = _jpeg_gain_map(src_path)
        except OSError:
            gm = None
        if gm:
            out.append(("picture", f"HDR gain map ({gm})"))
        try:
            tail = _jpeg_trailer_reason(src_path)
        except OSError:
            tail = None
        if tail:
            out.append(("picture", tail))
        try:
            segs = _jpeg_left_out(src_path)
        except (OSError, RuntimeError, struct.error, IndexError):
            segs = []
        if tail:
            segs = [x for x in segs if not x.startswith("APP2 MPF index")]
        out += [("metadata", x) for x in segs]
        return out
    try:
        with open(src_path, "rb") as f:
            if f.read(8) != _PNG_SIGNATURE:
                return out
        out += [("metadata", x) for x in (_png_left_out(src_path) or [])]
    except (OSError, RuntimeError, struct.error):
        pass
    return out


def _leftout_token_lines(src_path: Path) -> list:
    """The jxlphoto-leftout tokens of a lossy JPEG/PNG -> JXL (round 126),
    as -XMP-dc:Relation+= lines of _write_converted_metadata's last command:
    "picture" for a gain map or what follows the picture, "metadata" for a
    segment or chunk. Never into a jbrd archive (the caller's rule)."""
    toks = []
    for kind, what in _converted_leftout(src_path):
        if kind == "picture":
            slug = ("gain-map" if what.startswith("HDR gain map")
                    else "motion-photo" if "motion photo" in what.lower()
                    else "data-after-picture")
        else:
            slug = _leftout_slug(what)
        tok = _leftout_token(kind, slug)
        if tok not in toks:
            toks.append(tok)
    return ["-XMP-dc:Relation+=" + t for t in toks]


def _dry_run_list(dry_pairs, refused=(), distance=None, pixel_to_jxl=False,
                  edited=()) -> list:
    """Round 126 fix pass (B1 of the round's check): a dry run records the
    same list entries the real run would for everything decided before a
    write -- an up-to-date output's marks (_note_existing_leftout), what a
    pixel encode of a JPEG or PNG cannot carry (_note_converted_leftout: the
    readers only read the source), and the refusals (returned as the
    failures the real run would charge, for record_summary). What only a
    write can find (a pixel check that fails, a tool's error) is not in a
    dry run's list. Fix pass 2 (m7 of its check): the refusals go on the list
    as safety_gate entries, never into the old `failures` key, which a dry
    run left empty."""
    for s_, o, w in refused or ():
        _note_handled([(s_, o)])
        _note_not_perfect(s_, NP_SAFETY, f"refused: output {o} already exists and {w}",
                          output=o, action="would be refused")
    for s_, o, w in edited or ():
        _note_not_perfect(s_, NP_SAFETY, f"refused: the existing {Path(o).name} {w}",
                          output=o, action="would be refused")
    for f, out, go in dry_pairs:
        _note_handled([(f, out)])
        if not go:
            _note_existing_leftout(f, out)
            continue
        if not pixel_to_jxl or Path(out).suffix.lower() not in JXL_EXTS:
            continue
        try:
            jpeg = _is_jpeg_file(f)
        except OSError:
            continue
        try:
            lossless_jpeg = jpeg and float(distance or 0) == 0
        except (TypeError, ValueError):
            lossless_jpeg = False
        if not lossless_jpeg:
            _note_converted_leftout(f, out, planned=True)


def _note_existing_leftout(src_path: Path, output: Path) -> None:
    """Round 126: an output this run skips (up to date, or there already)
    whose jxlphoto-leftout marks say it did not carry everything stays on
    the run's list (the --sync that forgot, measured on v2.31.1). Read in
    Python from its plain XMP box (_xmp_leftout_marks: one open, no
    ExifTool); a JXL that cannot be read, or whose XMP is compressed, is
    not listed (cannot tell)."""
    if Path(output).suffix.lower() not in JXL_EXTS:
        return
    marks, why = _common._read_leftout_marks(output)
    if why:
        # Round 126 fix pass 2 (m2): a damaged output never stops the run.
        _note_not_perfect(src_path, _common.NP_UNVERIFIED, f"the jxlphoto-leftout marks of "
                          f"its existing JXL {Path(output).name} could not be read ({why})",
                          output=output, action="up to date; source kept")
        return
    for cls, what in _common._leftout_entries(marks or ()):
        _note_not_perfect(src_path, cls, f"{what} (its existing JXL carries the mark)",
                          output=output, action="up to date; source kept",
                          quiet=what == "ornt" and _png_turn_known(src_path, output))


def _note_converted_leftout(src_path: Path, output, planned=False) -> None:
    """Round 126: the run's list entries (class B or A) of what this JPEG or
    PNG's JXL does not carry (_converted_leftout). `planned`: a dry run, the
    output is not made (a file there is an older one)."""
    for kind, what in _converted_leftout(src_path):
        _note_not_perfect(src_path, NP_PICTURE if kind == "picture" else NP_METADATA,
                          what, output=output, action="source kept",
                          quiet=what.startswith("orNT (")
                          and _png_turn_known(src_path, None if planned else output))


def _note_png_chunks_left_out(src_path: Path, output=None) -> None:
    """One warning per PNG encoded to a JXL whose chunks did not all reach it
    (round 116, U-16), with or without a delete."""
    try:
        with open(src_path, "rb") as f:
            if f.read(8) != _PNG_SIGNATURE:
                return
        what = _png_left_out(src_path)
    except (OSError, RuntimeError, struct.error) as e:
        logger.warning(f"  >Not carried | {src_path.name} | its chunks could not be read "
                       f"({e}): this PNG is never deleted by its conversion")
        _note_not_perfect(src_path, NP_METADATA, f"its chunks could not be read ({e})",
                          output=output, action="source kept")
        return
    if what:
        _note_converted_leftout(src_path, output)
        if (len(what) == 1 and what[0].startswith("orNT (")
                and _png_turn_known(src_path, output)):
            logger.info(f"  >Not carried | {src_path.name} | {what[0]}: ImageMagick's note of "
                        f"the photo's turn, which the JXL says too: nothing is lost. This "
                        f"PNG is never deleted by its conversion")
            return
        logger.warning(f"  >Not carried | {src_path.name} | {'; '.join(what)}: the JXL holds "
                       f"the picture, its EXIF, XMP, colour and up to "
                       f"{_PNG_TOKEN_BUDGET:,} bytes of its other chunks only. This PNG is "
                       f"never deleted by its conversion")


def _note_jpeg_left_out(src_path: Path, output=None) -> None:
    """ONE warning per JPEG converted by its pixels that holds what the JXL
    does not (round 116, checker N-2): its HDR gain map (#641, said with the
    words "HDR gain map not carried"), the data after its picture (rc8, L3)
    and its header segments (U-08), joined; with or without a delete. The
    segment item naming an MPF index is left out when the data after the
    picture is already said (the same images). A check that cannot read the
    file is said too: the gates keep such a JPEG."""
    items = []
    try:
        kind = _jpeg_gain_map(src_path)
    except OSError as e:
        kind, items = None, [f"its gain map could not be checked ({e})"]
    try:
        tail = _jpeg_trailer_reason(src_path)
    except OSError as e:
        tail = f"what follows its picture could not be checked ({e})"
    if tail:
        items.append(tail)
    try:
        segs = _jpeg_left_out(src_path)
    except (OSError, RuntimeError, struct.error, IndexError) as e:
        segs = [f"its segments could not be read ({e})"]
    if tail:
        segs = [x for x in segs if not x.startswith("APP2 MPF index")]
    items += segs
    if not kind and not items:
        return
    # Round 126: on the run's list (B for the picture, A for the segments; a
    # check that could not read the file is listed as picture: kept).
    _note_converted_leftout(src_path, output)
    for _it in items:
        if "could not be" in _it:
            _note_not_perfect(src_path, NP_PICTURE, _it, output=output,
                              action="source kept")
    _hint = _whole_jpeg_hint(src_path, "the lossless transcode (--force-transcode) keeps the "
                                       "whole JPEG")
    if kind:
        head = f"HDR gain map not carried | {src_path.name} | {kind}"
        rest = f"; also {'; '.join(items)}" if items else ""
        logger.warning(f"  >{head}{rest}: the JXL holds the standard (SDR) picture, its "
                       f"EXIF, XMP and profile only; {_hint}. This JPEG is never deleted "
                       f"by a lossy conversion")
        return
    logger.warning(f"  >Not carried | {src_path.name} | {'; '.join(items)}: the JXL holds "
                   f"the picture, its EXIF, XMP and profile only; {_hint}. This JPEG is "
                   f"never deleted by a lossy conversion")


def _jpeg_trailer_keep_reason(src_path: Path, final_file: Path):
    """_gain_map_keep_reason's sibling (rc8, L3): a JPEG converted to a JXL
    without a jbrd box (a pixel re-encode) is not deleted when it holds more
    than its first picture (_jpeg_trailer_reason). A JPEG that cannot be read
    for the check is kept too. Told by its content (A-020, _is_jpeg_file)."""
    if final_file is None or final_file.suffix.lower() != ".jxl":
        return None
    try:
        if not _is_jpeg_file(src_path):
            return None
    except OSError:
        return "KEEP (could not read the source to tell whether it is a JPEG)"
    _jb = _jbrd_box_state(final_file)
    if _jb is None:
        return ("KEEP (the JXL could not be read to tell whether it is a lossless "
                "archive of the whole JPEG)")
    if _jb:
        return None
    try:
        what = _jpeg_trailer_reason(src_path)
    except OSError:
        return "KEEP (could not check what the JPEG holds after its picture)"
    if what:
        return (f"KEEP (the JPEG holds {what}, which this JXL does not — "
                f"{_whole_jpeg_hint(src_path)})")
    return None


def _lossy_decode_keep_reason(src_path: Path, final_file: Path):
    """Why a JXL decoded by the CONVERT path must not be deleted, or None
    (T-B of the 2026-11-03 audit, the owner's option 1). A derivative never
    deletes its master; neither does a decode that is not a copy of it: a
    JPEG (lossy) or a PNG below 16 bits per sample — the decoder keeps its
    JXLs for an 8-bit TIFF of a deeper source the same way. A 16-bit PNG is
    a full-depth decode and may replace the JXL; the bit-exact JPEG recovery
    (jbrd) goes through the transcode path and is not judged here."""
    if src_path.suffix.lower() not in JXL_EXTS:
        return None
    # A JXL this gate cannot open is not judged "no archive" (review N4) —
    # it is kept. The box read itself answers None for that too (A-041: a
    # file held between the two opens).
    try:
        with open(src_path, "rb") as _f:
            _f.read(12)
    except OSError as e:
        return f"KEEP (the JXL could not be read: {e})"
    # #692: a JPEG archive (jbrd) decoded by its PIXELS is not the archive:
    # the JPEG's own bytes — and an HDR gain map after it — live only in the
    # JXL. Only the bit-exact recovery (--force-transcode) may replace it.
    _jb = _jbrd_box_state(src_path)
    if _jb is None:
        return ("KEEP (the JXL could not be read to tell whether it is a JPEG "
                "archive — locked by another program, or gone?)")
    if _jb:
        return ("KEEP (a JPEG archive: a decode of its pixels leaves out the original "
                "JPEG's bytes — only the bit-exact recovery, --force-transcode, deletes it)")
    ext = final_file.suffix.lower()
    if ext in JPEG_EXTS:
        return ("KEEP (a JPEG decoded from a JXL is lossy, not a copy of it — only "
                "the bit-exact recovery of a JPEG archive deletes its JXL)")
    if ext in PNG_EXTS:
        depth = _png_bit_depth(final_file)
        if depth != 16:
            return (f"KEEP (a {depth if depth else '?'}-bit PNG may be a degraded copy "
                    f"of the JXL — only a 16-bit PNG replaces it)")
        # #622: a 16-bit PNG still is not a copy of a float or deeper JXL
        # (an animated one is: the PNG keeps the frames). jxlinfo and the
        # header read in Python; neither answering = keep (A-008, the
        # owner's decision #4).
        _red = _integer_decode_keep_reason(src_path, frames_kept=True)
        if _red == _INTEGER_DECODE_UNKNOWN:
            return f"KEEP ({_red})"
        if _red:
            return (f"KEEP (the JXL holds {_red}: a 16-bit PNG is not a full copy "
                    f"of it)")
        # #691, the PNGs written before it: a colour-converted PNG
        # (--to-srgb, --icc-profile) carried the master's provenance marks, so
        # a later --delete-skipped run took it for a copy. A faithful decode
        # embeds exactly the master's own profile (measured: lossless and
        # lossy masters); a PNG with another one is not a copy of it.
        try:
            _creator, _relation = _read_creator_and_relation(src_path)
            _master_icc = _carried_icc(_creator, _relation)
            _png_icc = _png_iccp(final_file)
        except Exception as e:
            # Review S3: a read that fails keeps this source; the gate goes on.
            return f"KEEP (the colour profiles could not be compared: {e})"
        if _master_icc and _png_icc and bytes(_png_icc) != bytes(_master_icc):
            return ("KEEP (the PNG's colour profile is not the JXL's own: a colour-converted "
                    "copy, not a copy of it)")
        # A5 (rc7): a master made from a TIFF carries the TIFF's own tags
        # (IPTC block, Photoshop resources, a scanner's private tags) as
        # jxlphoto-tifftag tokens, which only a JXL -> TIFF decode writes
        # back; a PNG holds none of them (#646). Once the TIFF is gone, the
        # master is their only copy.
        if any(t.startswith(TIFFTAG_PREFIX) for t in _relation):
            return ("KEEP (the JXL carries TIFF tags a PNG cannot hold — IPTC, Photoshop "
                    "or scanner data its TIFF had; only the decoder writes them back)")
        # Round 123 (the checker's B-1): the same for the tags of its tag box
        # (a TIFF's Photoshop block or private tags over 4 KB) -- and a box
        # or a mark that cannot be read, or that do not agree, keeps it too.
        try:
            _box = _common._tagbox_records(src_path)
        except _common._TagBoxError as e:
            return f"KEEP (its tag box cannot be read: {e})"
        if _box is not None or any(t.startswith(_common.TAGBOX_PREFIX) for t in _relation):
            return ("KEEP (the JXL's tag box holds TIFF tags a PNG cannot hold — Photoshop "
                    "or scanner data its TIFF had; only the decoder writes them back)")
        # The owner's decision #5: a page of a split multi-page TIFF (only the
        # decoder puts the pages back together) or a master whose extra
        # channel is a scanner's IR (a PNG calls it alpha) is not archived by
        # a 16-bit PNG. Same read as above (#734); a read that fails kept it.
        if _split_page_tokens(_relation):
            return ("KEEP (a page of a multi-page TIFF: only the decoder puts its pages "
                    "back together — a PNG of one page is not the archive)")
        if _extrasamples_not_alpha(_relation):
            return ("KEEP (its extra channel is a scanner's infrared, which a PNG holds "
                    "as alpha — only the decoder writes it back as it was)")
        # Round 123 (U-16): a JXL made from a PNG carries that PNG's chunks
        # as tokens; this PNG replaces it only when it holds them all again
        # (and none of the colour chunks the PNG did not have). A read that
        # fails keeps it.
        try:
            _chunk_problems = _png_chunk_round_trip_problems(_relation, src_path,
                                                             final_file)
        except Exception as e:
            return f"KEEP (the PNG's chunks could not be compared with the JXL's: {e})"
        if _chunk_problems:
            return ("KEEP (the PNG does not hold every chunk the JXL carries of its PNG: "
                    + ", ".join(f"{k} {kind}" for k, kind, _d in _chunk_problems[:4]) + ")")
    return None


_CANNOT_COMPARE = "KEEP (the picture could not be compared with its JXL: {})"
_NOT_THE_PICTURE = "KEEP (the JXL is not this picture: {})"
# The PSNR floor's words: a JXL this run wrote that falls below it is the
# file's ERROR (the owner's call, round 124's check N-2), not only a KEEP.
_BELOW_THE_FLOOR = "below the {} dB floor"
# Round 130 (#1132): above distance 1 the floor only tells another picture (5
# to 15 dB): a real grainy 8-bit scan reaches 24.6 dB at 3 and 23.8 at 10, and
# VERIFY_LOSSY_MIN_PSNR (25) called it "not this picture".
_FAR_FLOOR = 18.0
_PNG_CANNOT_COMPARE = "KEEP (the PNG could not be compared with its JXL: {})"
_PNG_NOT_THE_PICTURE = "KEEP (the PNG is not the picture this JXL holds: {})"


def _compare_failure_words(e) -> str:
    """Why a pixel comparison could not run, in the transcoder's words: the
    common decode names the encoder's ICC_PNG_STRATEGY for a lossy ICC blob."""
    if str(e).startswith("lossy ICC blob: djxl decodes it to linear sRGB"):
        return ("the JXL is lossy and keeps an ICC profile, and djxl returns its pixels in "
                "linear sRGB, not in the colours of that profile")
    if str(e).startswith("lossy ICC blob: "):
        # Round 116 (M-1): the conversion to the file's own profile failed.
        return ("the JXL is lossy and keeps an ICC profile, and its decode could not be "
                "converted to that profile: " + str(e)[len("lossy ICC blob: "):])
    return str(e)


def _decode_in_source_colours(jxl_path: Path, tmp: Path):
    """The pixels of a JXL in the colours of the source it was made from,
    for the delete gate's comparison (_converted_pixels_keep_reason). Round
    116 (M-1 of the round 114 review): a lossy JXL that keeps its source's
    ICC profile as a blob is decoded by djxl to LINEAR sRGB, never to that
    profile, and its source was kept on every run. Such a JXL is decoded
    again at 16 bits and converted with littleCMS (imagecodecs.cms_transform,
    relative colorimetric, the intent djxl names) from the profile djxl
    reports for its output (--icc_out) to the file's own (--orig_icc_out):
    measured on three real files (a camera's profile, a display profile, a
    Mac screenshot), 42 to 45 dB against the source and a mean ratio of
    1.000. An alpha channel is not converted, only carried. Any failure
    raises: the caller keeps the source."""
    try:
        return _decode_jxl_for_verify(jxl_path, Path(tmp), require_original_space=True)
    except RuntimeError as e:
        if not str(e).startswith("lossy ICC blob"):
            raise
    import numpy as np
    import imagecodecs
    again = Path(tmp) / "verify_source_colours.png"
    icc_args, out_icc, orig_icc = _djxl_icc_args(Path(tmp))
    r = _run_captured(["djxl", str(jxl_path), str(again), "--bits_per_sample=16"] + icc_args,
                      CODEC_TIMEOUT)
    if r.returncode != 0 or not again.exists():
        raise RuntimeError(f"djxl: {_stderr_tail(r.stderr)}")
    try:
        out_prof, orig_prof = out_icc.read_bytes(), orig_icc.read_bytes()
    except OSError:
        raise RuntimeError("lossy ICC blob: djxl did not report the profiles to convert "
                           "between") from None
    if not out_prof or not orig_prof:
        raise RuntimeError("lossy ICC blob: djxl reported an empty profile")
    arr = imagecodecs.png_decode(again.read_bytes())
    if arr.dtype != np.uint16:
        raise RuntimeError(f"lossy ICC blob: a 16-bit decode came back as {arr.dtype}")
    grey = arr.ndim == 2 or (arr.ndim == 3 and arr.shape[2] in (1, 2))
    if arr.ndim == 3 and arr.shape[2] in (2, 4):
        colour, alpha = arr[..., :-1], arr[..., -1:]
    else:
        colour, alpha = arr, None
    if colour.ndim == 3 and colour.shape[2] == 1:
        colour = colour[..., 0]
    try:
        conv = imagecodecs.cms_transform(
            np.ascontiguousarray(colour), out_prof, orig_prof,
            colorspace="gray" if grey else "rgb", outcolorspace="gray" if grey else "rgb",
            outdtype=np.uint16, intent=imagecodecs.CMS.INTENT.RELATIVE_COLORIMETRIC)
    except Exception as e:
        raise RuntimeError(f"lossy ICC blob: littleCMS could not convert its decode to the "
                           f"file's own profile ({type(e).__name__}: {e})") from None
    if conv.shape[:2] != arr.shape[:2]:
        raise RuntimeError("lossy ICC blob: the colour conversion changed the picture's size")
    if alpha is None:
        return conv
    if conv.ndim == 2:
        conv = conv[..., None]
    return np.concatenate([conv, alpha], axis=-1)


def _jxl_says_lossless(jxl_path: Path):
    """jxlinfo's word on a JXL: True "(possibly) lossless", False "lossy",
    None when it cannot tell (no jxlinfo, an error, no such line)."""
    m = re.search(r"^JPEG XL (?:image|animation),[^\n]*", _jxlinfo_text(jxl_path) or "",
                  re.M)
    if not m:
        return None
    if "lossless" in m.group(0):
        return True
    if "lossy" in m.group(0):
        return False
    return None


def _image_pixels(path: Path):
    """The pixels of a JPEG or PNG as stored (imagecodecs; never PIL, which
    quantises 16-bit RGB PNGs to 8 bits), chosen by content. Raises on any
    failure, and for a JPEG of other than 1 or 3 components (CMYK: not the
    RGB the JXL holds)."""
    import imagecodecs
    data = path.read_bytes()
    if data[:2] == b"\xff\xd8":
        frame = _jpeg_frame(path)
        if frame is not None and frame[2] not in (1, 3):
            raise RuntimeError(f"a JPEG of {frame[2]} components (CMYK?) is not "
                               f"compared with the RGB a JXL holds")
        return imagecodecs.jpeg_decode(data)
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return imagecodecs.png_decode(data)
    raise RuntimeError("the source is neither a JPEG nor a PNG by its content")


def _significant_bits_reason(a, b, sbit, src_dtype):
    """A lossless JXL whose pixels are not the source's (`a`, `b`: canonical
    16-bit arrays): None when the source PNG's sBIT says it holds fewer bits
    than it stores and the two agree at that precision, within 1 (checker
    M-2: cjxl keeps the significant bits only -- "12-bit RGB" for a 16-bit
    PNG with sBIT 12 -- and its conversion of a value padded with zeros
    rounds the last of those bits; measured: 1 at most; exact below 3 bits,
    checker R-1 of round 114), else the KEEP."""
    import numpy as np
    full = 16 if src_dtype == np.uint16 else 8
    sig = list(sbit or b"")
    if not sig or min(sig) < 1 or min(sig) >= full:
        return _NOT_THE_PICTURE.format("a lossless JXL that does not decode to the same pixels")
    chans = a.shape[-1] if a.ndim >= 3 and a.shape[-1] in (2, 3, 4) else 1
    bits = sig if len(sig) == chans else [min(sig)] * chans
    # Round 130 (#1136): does the picture hold more than its sBIT says? Samples
    # of s significant bits, however they are widened (zeros, repetition), are
    # one stored value per s-bit value.
    for c, s in enumerate(bits):
        values = np.flatnonzero(np.bincount(
            (a[..., c] if chans > 1 else a).ravel(), minlength=65536))
        if len(values) > len(np.unique(values >> (16 - min(s, 16)))):
            return _NOT_THE_PICTURE.format(
                f"the PNG's sBIT chunk names {s} significant bits, its pixels hold more, and "
                f"cjxl kept only those: write the PNG again without the chunk (magick in.png "
                f"out.png leaves it out) and convert that one")
    worst = 0
    for c, s in enumerate(bits):
        sa = a[..., c] if chans > 1 else a
        sb = b[..., c] if chans > 1 else b
        scale = ((1 << min(s, 16)) - 1) / 65535.0
        qa = np.rint(sa.astype(np.float64) * scale)
        qb = np.rint(sb.astype(np.float64) * scale)
        worst = max(worst, int(np.abs(qa - qb).max()))
    # Checker R-1 of round 114: the one-step tolerance only from 3 significant
    # bits on. At 1 bit every value is 0 or 1, and two different pictures
    # were never more than 1 apart: any JXL passed.
    if worst <= (1 if min(bits) >= 3 else 0):
        return None
    return _NOT_THE_PICTURE.format(
        f"a lossless JXL that does not decode to the same pixels, not even at the "
        f"{min(bits)} significant bits the PNG's sBIT gives (off by {worst})")


def _converted_pixels_keep_reason(src_path: Path, final_file: Path, any_name: bool = False,
                                  distance=None):
    """Round 114 (U-07): why a JPEG or PNG whose JXL is a PIXEL encode (no
    jbrd box) must not be deleted, or None. The JXL is decoded (djxl, in the
    source's own colours) and compared with the source decoded by another
    reader (imagecodecs), turned by the JXL's orientation (djxl returns it
    upright): a lossless JXL must give the same pixels, a lossy one the mean
    within VERIFY_LOSSY_MIN_MEAN_RATIO and VERIFY_LOSSY_MIN_PSNR (the colour
    of fully transparent pixels is not counted: a lossy encode may change
    it). Before, the gate read the JXL's boxes only: a JXL of a grey half of
    the picture deleted its JPEG. Anything that prevents the comparison
    keeps the source (no numpy/imagecodecs: the owner's decision D-14; a
    CMYK JPEG; a JXL djxl decodes to other colours, a lossy ICC blob).
    `any_name` (round 126): the JXL is the run's temp of a .jxl output
    (encode_to_jxl's check before the swap), whatever its own name.
    `distance` (round 130): what it was encoded at, where that is known: a
    wrong part fails it too (_common._wrong_part), and above 1 the floor of
    the whole picture is _FAR_FLOOR at most."""
    if final_file is None or (final_file.suffix.lower() != ".jxl" and not any_name):
        return None
    if src_path.suffix.lower() in JXL_EXTS:
        return None
    _jb = _jbrd_box_state(final_file)
    if _jb is None or _jb:
        return None         # the gate's own branches: A-041's keep, the reconstruction
    # Round 115 (U-04): a JXL whose codestream is not the one its integrity
    # record names (or cannot be checked) proves nothing; one without a
    # record (written before 2.31.1) is compared as before.
    _cs_state, _cs_why = _codesum_problem(final_file)
    if _cs_state == "bad":
        return _NOT_THE_PICTURE.format(f"the JXL: {_cs_why}")
    if _cs_state == "unread":       # not known to be another picture
        return _CANNOT_COMPARE.format(f"the JXL: {_cs_why}")
    try:
        import numpy as np
        import imagecodecs  # noqa: F401
    except ImportError as e:
        return _CANNOT_COMPARE.format(f"numpy and imagecodecs are needed for the check ({e})")
    try:
        head = _png_head_chunks(src_path)       # {} for a JPEG
        anim = _jxl_is_animation(final_file)
        if anim != ("acTL" in head):
            raise RuntimeError("one of the source and the JXL is an animation and the other "
                               "is not")
        orientation = _jxl_orientation(final_file)
        if orientation is None:
            raise RuntimeError("the JXL's orientation could not be read")
        with tempfile.TemporaryDirectory(prefix="jxl_verify_", dir=TEMP_DIR) as tmp:
            if anim:
                # Checker M-3: an APNG's JXL is an animation; every frame is
                # compared (imagecodecs composes the APNG's frames, djxl
                # writes the JXL's as an APNG of the source's depth).
                src = imagecodecs.apng_decode(src_path.read_bytes())
                src = np.stack([_orient_upright(fr, orientation) for fr in src])
                bits = 16 if src.dtype == np.uint16 else 8
                again = Path(tmp) / "verify_frames.png"
                icc_args, out_icc, orig_icc = _djxl_icc_args(Path(tmp))
                r = _run_captured(["djxl", str(final_file), str(again),
                                   f"--bits_per_sample={bits}"] + icc_args, CODEC_TIMEOUT)
                if r.returncode != 0 or not again.exists():
                    raise RuntimeError(f"djxl: {_stderr_tail(r.stderr)}")
                if _decoded_in_original_space(out_icc, orig_icc) is False:
                    raise RuntimeError("lossy ICC blob: djxl decodes it to linear sRGB")
                dec = imagecodecs.apng_decode(again.read_bytes())
            else:
                src = _orient_upright(_image_pixels(src_path), orientation)
                # Round 116 (M-1): a lossy ICC blob is converted to the
                # file's own profile, then compared like any other.
                dec = _decode_in_source_colours(final_file, Path(tmp))
        a, b = _canon_pixels(src), _canon_pixels(dec)
    except Exception as e:
        return _CANNOT_COMPARE.format(_compare_failure_words(e))
    if a.shape != b.shape:
        return _CANNOT_COMPARE.format(f"the source is {a.shape}, the JXL decodes to {b.shape}")
    if np.array_equal(a, b):
        return None
    lossless = _jxl_says_lossless(final_file)
    if lossless is True:
        return _significant_bits_reason(a, b, head.get("sBIT"), src.dtype)
    if lossless is None:
        return _CANNOT_COMPARE.format("its pixels are not the same and jxlinfo could not tell "
                                      "whether it is lossless")
    if a.ndim == (4 if anim else 3) and a.shape[-1] in (2, 4):
        # A lossy encode may give the colour under alpha 0 any value.
        clear = (a[..., -1] == 0) & (b[..., -1] == 0)
        if clear.any():
            a = a.copy()
            b = b.copy()
            a[clear] = 0
            b[clear] = 0
    s_mean, d_mean, mse, worst = _pixel_stats(a, b)
    ratio = (d_mean / s_mean) if s_mean > 0 else (1.0 if d_mean == 0 else 0.0)
    psnr = float("inf") if mse <= 0 else 10.0 * math.log10((65535.0 ** 2) / mse)
    lo = VERIFY_LOSSY_MIN_MEAN_RATIO
    hi = 1.0 / lo if lo > 0 else float("inf")
    detail = f"mean ratio {ratio:.3f}, PSNR {psnr:.1f} dB"
    if not (lo <= ratio <= hi):
        return _NOT_THE_PICTURE.format(f"{detail} -- brightness is not the source's")
    floor = (min(VERIFY_LOSSY_MIN_PSNR, _FAR_FLOOR) if (distance or 0) > 1
             else VERIFY_LOSSY_MIN_PSNR)
    if psnr < floor:
        return _NOT_THE_PICTURE.format(f"{detail} -- " + _BELOW_THE_FLOOR.format(floor))
    part = _common._wrong_part(worst, distance)
    if part:
        return _NOT_THE_PICTURE.format(f"{detail}, but {part}")
    return None


# Round 126: the pixel verdicts encode_to_jxl reached this run, for the
# delete gate (_pixel_verdict): (normcase(output), its size and date, the
# source's path, size and date) -> the reason or None. Run state.
_PIXEL_VERDICTS = {}
_PIXEL_VERDICTS_LOCK = threading.Lock()


def _pixel_identity(src_path, jxl_path, name=None):
    """The key of a pixel verdict, or None when a file cannot be stat'ed."""
    try:
        a, b = os.stat(jxl_path), os.stat(src_path)
    except OSError:
        return None
    return (os.path.normcase(os.path.abspath(str(name or jxl_path))), a.st_size,
            a.st_mtime_ns, os.path.normcase(os.path.abspath(str(src_path))), b.st_size,
            b.st_mtime_ns)


def _remember_pixel_verdict(src_path, write_path, final_path, why) -> None:
    """Remember the check of `write_path` under the name it takes
    (os.replace keeps its size and date)."""
    key = _pixel_identity(src_path, write_path, name=final_path)
    if key is not None:
        with _PIXEL_VERDICTS_LOCK:
            _PIXEL_VERDICTS[key] = why


def _pixel_verdict(src_path: Path, final_file: Path):
    """_converted_pixels_keep_reason for the delete gate: the verdict
    encode_to_jxl reached for these very files this run, else the check."""
    key = _pixel_identity(src_path, final_file)
    if key is not None:
        with _PIXEL_VERDICTS_LOCK:
            if key in _PIXEL_VERDICTS:
                return _PIXEL_VERDICTS[key]
    return _converted_pixels_keep_reason(src_path, final_file)


def _exported_png_keep_reason(src_path: Path, final_file: Path):
    """Round 114 (U-06): why a JXL whose 16-bit PNG this run wrote must not be
    deleted, or None -- after _verify_file_integrity (every chunk's CRC, the
    image data inflated whole). (a) The PNG's coded image is still the one
    its jxlphoto-pixsum records (_export_recorded_sum, written as the
    export's last metadata write); (b) its pixels, read by imagecodecs, are
    the JXL's own, decoded again by djxl at the PNG's depth. Before, the
    gate looked for "IEND" in the last 64 KB. Anything that prevents either
    check keeps the JXL."""
    if (final_file is None or src_path.suffix.lower() not in JXL_EXTS
            or final_file.suffix.lower() not in PNG_EXTS):
        return None
    # Round 115 (U-04): a JXL whose codestream is not the one its integrity
    # record names is not deleted on the strength of a decode of it.
    _cs_state, _cs_why = _codesum_problem(src_path)
    if _cs_state == "bad":
        return _PNG_NOT_THE_PICTURE.format(f"the JXL: {_cs_why}")
    if _cs_state == "unread":       # not known to be another picture
        return _PNG_CANNOT_COMPARE.format(f"the JXL: {_cs_why}")
    recorded = _export_recorded_sum(final_file)
    if recorded is False:
        return _PNG_CANNOT_COMPARE.format("its pixel record could not be read")
    if recorded is None:
        return _PNG_CANNOT_COMPARE.format("it carries no pixel record (jxlphoto-pixsum)")
    now = _coded_image_sum(final_file)
    if now is None:
        return _PNG_CANNOT_COMPARE.format("its image data could not be read")
    if now != recorded:
        return _PNG_NOT_THE_PICTURE.format("its image data is not what was written")
    try:
        import numpy as np
        import imagecodecs
    except ImportError as e:
        return _PNG_CANNOT_COMPARE.format(f"numpy and imagecodecs are needed for the check ({e})")
    try:
        # #622: an animation's 16-bit PNG keeps every frame (an APNG):
        # compared frame by frame.
        anim = _jxl_is_animation(src_path)
        read = imagecodecs.apng_decode if anim else imagecodecs.png_decode
        png = read(final_file.read_bytes())
        with tempfile.TemporaryDirectory(prefix="jxl_verify_", dir=TEMP_DIR) as tmp:
            dec = (None if anim else
                   _decode_jxl_for_verify(src_path, Path(tmp), require_original_space=True))
            if dec is None or dec.dtype != png.dtype:
                # djxl's PAM keeps the file's depth (an 8-bit master) and
                # holds one frame; the export asked djxl for a PNG of the
                # PNG's depth: decoded again that way.
                bits = 16 if png.dtype == np.uint16 else 8
                again = Path(tmp) / "verify_depth.png"
                icc_args, out_icc, orig_icc = _djxl_icc_args(Path(tmp))
                r = _run_captured(["djxl", str(src_path), str(again),
                                   f"--bits_per_sample={bits}"] + icc_args, CODEC_TIMEOUT)
                if r.returncode != 0 or not again.exists():
                    raise RuntimeError(f"djxl: {_stderr_tail(r.stderr)}")
                if _decoded_in_original_space(out_icc, orig_icc) is False:
                    raise RuntimeError("lossy ICC blob: djxl decodes it to linear sRGB")
                dec = read(again.read_bytes())
        a, b = _canon_pixels(png), _canon_pixels(dec)
    except Exception as e:
        return _PNG_CANNOT_COMPARE.format(_compare_failure_words(e))
    if a.shape != b.shape:
        return _PNG_NOT_THE_PICTURE.format(f"the PNG is {a.shape}, the JXL decodes to {b.shape}")
    if not np.array_equal(a, b):
        return _PNG_NOT_THE_PICTURE.format("its pixels differ from the JXL's")
    return None


def _origin_marker_lines(src_path: Path) -> list:
    """The dc:Relation line giving a JPEG/PNG -> JXL pixel re-encode its
    jxlphoto-origin when the source has none and is clean (see ORIGIN_PREFIX).
    An inherited origin is already copied by _copy_metadata."""
    ext = src_path.suffix.lower()
    if ext in JPEG_EXTS:
        fresh = "jpeg"
    elif ext in PNG_EXTS:
        depth = _png_bit_depth(src_path)
        fresh = f"png{depth}" if depth in (8, 16) else "png"
    else:
        return []
    tokens, record = _read_origin_inputs(src_path)
    value, inherited = _origin_for_output(tokens, record, fresh)
    if value is None or inherited:
        return []
    return ["-XMP-dc:Relation+=" + ORIGIN_PREFIX + _argfile_safe(value)]


_resize_geometry = _common._resize_geometry


def _sharpen_args(*a, **k): return _common._sharpen_args(_G, *a, **k)


_resize_label = _common._resize_label


_derived_label = _common._derived_label


def _read_thumb_markers_batch(paths: list) -> set:
    """normcased paths of the JXLs among `paths` marked jxlphoto-thumb (the
    thumbnail page of a split TIFF) or that are a camera's unflagged 160 px
    thumbnail page (_is_camera_thumbnail_page), in as few exiftool calls as
    possible. A batch that cannot be read marks nothing: its files are
    converted as before."""
    found = set()

    def on_data(chunk, r, data):
        for entry in data:
            src = entry.get("SourceFile")
            rel = entry.get("Relation")
            if src is None or rel is None:
                continue
            values = rel if isinstance(rel, list) else [str(rel)]
            # A scan's IR mask page too (rc7, F4: _is_mask_page).
            if (any(str(t).strip() == THUMB_FLAG for t in values)
                    or _is_camera_thumbnail_page(values, entry.get("ImageWidth"),
                                                 entry.get("ImageHeight"))
                    or _is_mask_page(values)):
                found.add(os.path.normcase(str(Path(src))))

    def on_error(chunk, e):
        logger.debug(f"Thumbnail-page check: marker batch failed ({e})")

    _exiftool_batch(paths, ("-j", "-s", "-s", "-XMP-dc:Relation", "-ImageWidth",
                            "-ImageHeight", "-charset", "FileName=UTF8", "-charset", "UTF8"),
                    "Thumbnail markers", on_data, on_error=on_error)
    return found


_DERIVED_INPUT_LABELS: dict = {}

_XMP_APP1_HEADS = (b"http://ns.adobe.com/xap/1.0/\x00", b"http://ns.adobe.com/xmp/extension/\x00")


def _image_xmp_find(path: Path, fn, notes=None):
    """The walk of _image_xmp_mentions with a callback: `fn` gets each XMP
    payload (a JPEG's APP1 that starts with one of _XMP_APP1_HEADS, a PNG's
    XMP text) and returns None to go on or a value to stop with. Returns
    (True, value) when `fn` stopped it, (False, None) when there is no XMP
    left to read — a JPEG's image data came first, a PNG was walked to its
    IEND —, (None, None) when the file cannot be read or is not what its
    name says — "cannot tell". Read in Python, the headers only.

    A PNG is walked to its IEND (A-007): an editor can write its XMP after
    the IDAT, or as a zTXt/tEXt "Raw profile type xmp" (ImageMagick). Any
    tEXt/zTXt/iTXt whose keyword holds "xmp" that this walk does not read —
    every one but an iTXt "XML:com.adobe.xmp" before the IDAT — makes the
    answer "cannot tell" (None) unless `fn` stopped first, and is noted in
    `notes` (a list, "png-xmp-unread") so a caller can ask ExifTool."""
    import zlib
    try:
        with open(path, "rb") as f:
            head = f.read(8)
            if head[:2] == b"\xff\xd8":
                f.seek(2)
                while True:
                    seg = f.read(4)
                    if len(seg) < 4 or seg[0] != 0xFF:
                        return (None, None)
                    marker = seg[1]
                    if marker == 0xFF:
                        f.seek(-3, 1)
                        continue
                    if marker == 0x01 or 0xD0 <= marker <= 0xD8:
                        f.seek(-2, 1)
                        continue
                    if marker in (0xDA, 0xD9):
                        return (False, None)
                    size = struct.unpack(">H", seg[2:4])[0]
                    if size < 2:
                        return (None, None)
                    if marker == 0xE1:
                        data = f.read(size - 2)
                        if data.startswith(_XMP_APP1_HEADS):
                            got = fn(data)
                            if got is not None:
                                return (True, got)
                    else:
                        f.seek(size - 2, 1)
            if head == b"\x89PNG\r\n\x1a\n":
                seen_idat = unread = False
                while True:
                    ch = f.read(8)
                    if len(ch) < 8:
                        return (None, None)
                    n = struct.unpack(">I", ch[:4])[0]
                    kind = ch[4:8]
                    if kind == b"IEND":
                        return (None, None) if unread else (False, None)
                    if kind == b"IDAT":
                        seen_idat = True
                        f.seek(n + 4, 1)
                        continue
                    if kind in (b"iTXt", b"tEXt", b"zTXt"):
                        data = f.read(n)
                        if len(data) != n:
                            return (None, None)
                        f.seek(4, 1)
                        keyword = data.split(b"\x00", 1)[0]
                        if b"xmp" not in keyword.lower():
                            continue
                        if (kind == b"iTXt" and not seen_idat
                                and data.startswith(b"XML:com.adobe.xmp\x00")
                                and len(data) > 19):
                            compressed = data[18] == 1
                            rest = data[20:]
                            for _ in range(2):          # language tag, translated keyword
                                rest = rest[rest.index(b"\x00") + 1:]
                            text = zlib.decompress(rest) if compressed else rest
                            got = fn(text)
                            if got is not None:
                                return (True, got)
                            continue
                        # XMP this walk does not read (A-007): cannot tell.
                        unread = True
                        if notes is not None:
                            notes.append("png-xmp-unread")
                        continue
                    f.seek(n + 4, 1)
            return (None, None)
    except (OSError, ValueError, zlib.error, struct.error):
        return (None, None)


def _image_xmp_mentions(path: Path, needle: bytes):
    """True when a JPEG's XMP segments (APP1, standard and extended, before
    the image data) or a PNG's XMP chunk (iTXt "XML:com.adobe.xmp", before
    IDAT) hold `needle`; False when they do not; None when the file cannot be
    read, is not what its name says, or is a PNG with XMP this walk does not
    read (_image_xmp_find, A-007) — "cannot tell". Read in Python, the
    headers only: an ExifTool pass reads every JPEG to its end."""
    return _image_xmp_find(path, lambda d: True if needle in d else None)[0]


def _made_here(path) -> bool:
    """Did this toolkit make the JPEG or PNG, by a mark in its XMP? Not by jxlphoto-origin
    alone: photo-origin-tag writes that one into the user's own exports. True as well when
    its XMP cannot be read: no verdict."""
    return _image_xmp_find(
        path, lambda d: True if _common._MADE_HERE_RE.search(d) else None)[0] is not False


def _coded_image_sum(path: Path) -> Optional[str]:
    """"c1:<md5>" of the coded image of a JPEG or PNG — what an edit of the
    pixels changes and a metadata write does not (measured: ExifTool copies
    these bytes as they are) — or None when the file cannot be read or is not
    what its name says ("cannot tell"). JPEG: every segment before the first
    scan but APPn and COM, then everything from the first SOS to the end.
    PNG: IHDR, PLTE, tRNS and the data of every IDAT."""
    h = hashlib.md5()
    try:
        with open(path, "rb") as f:
            head = f.read(8)
            if head[:2] == b"\xff\xd8":
                f.seek(2)
                while True:
                    seg = f.read(4)
                    if len(seg) < 4 or seg[0] != 0xFF:
                        return None
                    marker = seg[1]
                    if marker == 0xFF:
                        f.seek(-3, 1)
                        continue
                    if marker == 0x01 or 0xD0 <= marker <= 0xD8:
                        f.seek(-2, 1)
                        continue
                    if marker == 0xD9:
                        return None             # the end before any scan
                    if marker == 0xDA:
                        h.update(seg)
                        while True:
                            block = f.read(1 << 20)
                            if not block:
                                break
                            h.update(block)
                        return "c1:" + h.hexdigest()
                    size = struct.unpack(">H", seg[2:4])[0]
                    if size < 2:
                        return None
                    if 0xE0 <= marker <= 0xEF or marker == 0xFE:
                        f.seek(size - 2, 1)
                        continue
                    data = f.read(size - 2)
                    if len(data) != size - 2:
                        return None
                    h.update(seg)
                    h.update(data)
            if head == b"\x89PNG\r\n\x1a\n":
                seen_idat = False
                while True:
                    ch = f.read(8)
                    if len(ch) < 8:
                        return None
                    n = struct.unpack(">I", ch[:4])[0]
                    kind = ch[4:8]
                    if kind == b"IEND":
                        return ("c1:" + h.hexdigest()) if seen_idat else None
                    if kind in (b"IHDR", b"PLTE", b"tRNS", b"IDAT"):
                        if kind != b"IDAT":
                            h.update(kind)
                        else:
                            seen_idat = True
                        left = n
                        while left:
                            block = f.read(min(left, 1 << 20))
                            if not block:
                                return None
                            h.update(block)
                            left -= len(block)
                        f.seek(4, 1)
                    else:
                        f.seek(n + 4, 1)
            return None
    except (OSError, struct.error):
        return None


def _export_pixsum_lines(out_path: Path) -> list:
    """The dc:Relation line that records this export's coded image (L2), for
    the LAST metadata write of decode_to_image: nothing after it changes
    those bytes. [] (and one warning) when the sum cannot be computed: the
    export is then judged as one of an older version."""
    value = _coded_image_sum(out_path)
    if value is None:
        logger.warning(f"  >no pixel record written (the file's image data could not "
                       f"be read back) | {out_path.name}")
        return []
    return ["-XMP-dc:Relation+=" + PIXSUM_PREFIX + value]


_PIXSUM_VALUE_RE = re.compile(re.escape(PIXSUM_PREFIX.encode("ascii")) + rb"([^<\s\"']+)")


def _export_recorded_sum(path: Path, ask_exiftool: bool = True):
    """The jxlphoto-pixsum value a JPEG/PNG carries: the string, None when it
    has none, False when that cannot be told. Read in Python (the XMP before
    the image data); a file with extended XMP (the value could sit across two
    segments), a PNG with XMP the walk does not read (zTXt/tEXt, or after the
    IDAT: A-007) or a file the walk cannot read is asked of ExifTool — never
    in a dry run (ask_exiftool=False: then "cannot tell" stays False)."""
    found, extended = [], []

    def cb(d):
        found.extend(_PIXSUM_VALUE_RE.findall(d))
        if d.startswith(_XMP_APP1_HEADS[1]):
            extended.append(1)
        return None                     # walk to the end

    state = _image_xmp_find(path, cb, notes=extended)[0]
    # A JPEG whose walk ends early (cut before its first scan) answers "cannot
    # tell" although the record was already read: use it, so a dry run says
    # what the real run will (e2e S1, 261127).
    if not extended and (state is False or found):
        return found[-1].decode("ascii", "replace") if found else None
    if not ask_exiftool:
        return False
    try:
        r = _run_exiftool_argfile(["-j", "-XMP-dc:Relation", str(path)],
                                  timeout=EXIFTOOL_TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        return False
    if r.returncode != 0 or not r.stdout:
        return False
    try:
        rel = json.loads(r.stdout)[0].get("Relation", [])
    except (ValueError, IndexError, AttributeError, TypeError):
        return False
    values = rel if isinstance(rel, list) else [rel]
    ours = [str(v)[len(PIXSUM_PREFIX):] for v in values if str(v).startswith(PIXSUM_PREFIX)]
    return ours[-1] if ours else None


# Why an export is refused when its image data no longer matches its record;
# with --overwrite, the one reason that is said when it is replaced (Q1).
_EXPORT_EDITED_WHY = ("was EDITED after this tool exported it (its image data no longer "
                      "matches the export)")
# A file that carries the record but fails the integrity check (cut by a crash,
# a full disk, a copy that stopped): nobody edited it. Refused the same way,
# but never called "edited" nor listed with the edited exports (e2e S2).
_EXPORT_DAMAGED_WHY = ("is DAMAGED (it fails the integrity check — truncated by a crash or a "
                       "copy that stopped?) and no longer matches the export this tool wrote")


def _export_edited(path: Path, ask_exiftool: bool = True) -> Optional[str]:
    """Why an existing JPEG/PNG export must not be written over — it carries
    this tool's pixel record and its image data no longer matches it (an
    editor keeps the marks; _EXPORT_EDITED_WHY), or it is damaged
    (_EXPORT_DAMAGED_WHY) — or None. No record: None, judged as before.
    Fails closed: a record that cannot be read or compared is a reason too."""
    recorded = _export_recorded_sum(path, ask_exiftool)
    if recorded is None:
        return None
    if recorded is False:
        return ("could not be read (a pixel record, if it has one, could not be checked)"
                if ask_exiftool else None)
    now = _coded_image_sum(path)
    if now != recorded and not _verify_file_integrity(path):
        return _EXPORT_DAMAGED_WHY
    if now is None:
        return "could not be read to compare with the export this tool wrote"
    if now != recorded:
        return _EXPORT_EDITED_WHY
    return None


def _dry_edited_exports(dry_pairs, explicit_overwrite) -> list:
    """[(src, out, why)] of the pairs a real run would refuse for L2: an
    existing JPEG/PNG export of a JXL, about to be written over without
    --overwrite, whose image data no longer matches its pixel record. Python
    only (no ExifTool in a dry run). A file whose record only ExifTool can
    read is named, not judged."""
    if explicit_overwrite:
        return []
    out = []
    for f, o, go in dry_pairs:
        if (go and f.suffix.lower() in JXL_EXTS
                and o.suffix.lower() in (JPEG_EXTS | PNG_EXTS)
                and _path_state(o) != _PATH_ABSENT):
            why = _export_edited(o, ask_exiftool=False)
            if why:
                out.append((f, o, why))
            elif _export_recorded_sum(o, ask_exiftool=False) is False:
                # Extended XMP, or a file the walk cannot read: only ExifTool
                # can tell, and a dry run starts none (review 3, S2).
                logger.info(f" DRY | not checked for an edit (its XMP needs ExifTool, which "
                            f"a dry run does not start; the real run checks it) | {o.name}")
    return out


def _log_dry_replaced_exports(dry_pairs) -> None:
    """--overwrite --dry-run: one line per existing export the real run will
    replace although it no longer matches its pixel record — the dry run is
    where a REBUILD is looked at first, and Q1 is "never silent" (e2e S3).
    No count changes: those files are converted."""
    for _f, o, why in _dry_edited_exports(dry_pairs, False):
        what = ("an edited export" if why == _EXPORT_EDITED_WHY else
                "a damaged export" if why == _EXPORT_DAMAGED_WHY else
                "an export whose pixel record could not be checked")
        logger.warning(f" DRY | would REPLACE {what} | {o.name}")


def _log_edited_replaced(*a, **k): return _common._log_edited_replaced(_G, *a, **k)



def _output_missing_or_older(src: Path, out: Path) -> bool:
    """True when `out` does not exist or is older than `src` (a stat that
    fails counts as "missing"): a pair a run would write."""
    try:
        o = os.stat(out)
    except OSError:
        return True
    try:
        return os.stat(src).st_mtime > o.st_mtime
    except OSError:
        return True


def _drop_derivative_pairs(pairs, mode, overwrite=False):
    """The pairs minus the sources that carry a jxlphoto-derived marker —
    modes 6/7 without an explicit subfolder (the 261103 review of delivery A,
    S2). A derivative JXL next to its master shares the master's name and
    lands on the same JPEG/PNG; a JPEG/PNG export (resized, colour-converted)
    is a copy made from a master, never a source to archive and delete (rc7,
    A4). A source whose marker cannot be read is kept (the duplicate-output
    check still guards it). The labels are remembered for the run: auto mode
    plans twice."""
    if not (mode == 6 or (mode == 7 and not EXPORT_JPEG_SUBFOLDER)):
        return pairs
    srcs = [str(s) for s, _o in pairs if s.suffix.lower() in JXL_EXTS]
    todo = [p for p in srcs if p not in _DERIVED_INPUT_LABELS]
    if todo:
        _DERIVED_INPUT_LABELS.update(_read_derived_markers_batch(todo))
    _needle = DERIVED_XMP_PREFIX.encode("ascii")
    _shared = {}
    for _s, o in pairs:
        _k = os.path.normcase(str(o))
        _shared[_k] = _shared.get(_k, 0) + 1
    for s, o in pairs:
        if (s.suffix.lower() in JPEG_EXTS or s.suffix.lower() in PNG_EXTS) \
                and str(s) not in _DERIVED_INPUT_LABELS \
                and (DELETE_SOURCE or overwrite
                     or _shared[os.path.normcase(str(o))] > 1
                     or _output_missing_or_older(s, o)):
            # Read only where it matters — the pair would write (a missing or
            # older output, --overwrite), a delete is armed, or another source
            # lands on the same output (the duplicate abort sees it: the
            # review's S2). A --sync run over an archived library reads nothing.
            _DERIVED_INPUT_LABELS[str(s)] = (DERIVED_XMP_PREFIX
                                             if _image_xmp_mentions(s, _needle) else None)
    kept = [(s, o) for s, o in pairs if not _DERIVED_INPUT_LABELS.get(str(s))]
    _n = len(pairs) - len(kept)
    if _n:
        logger.info(f"Ignored {_n} derivative file(s) below the export marker (they carry a jxlphoto-derived marker: copies made from a master, not masters) — to process them, run mode 7 with --export-subfolder set to their folder")
    return kept


def _skip_thumbnail_pages(pairs, dry_run=False):
    """The pairs minus those whose source is the THUMBNAIL page of a split
    TIFF (<name>_page1_thumbnail.jxl, marked jxlphoto-thumb): a resized,
    sharpened or colour-converted copy is made of the photo, not of the
    preview its TIFF carried (#555, the transcoder's side of the
    recompressor's #552). Logged once. A dry run reads no marker (it runs no
    subprocess), so its preview still lists them."""
    if dry_run:
        return pairs
    thumbs = _read_thumb_markers_batch([s for s, _o in pairs
                                        if s.suffix.lower() == ".jxl"])
    if not thumbs:
        return pairs
    kept = [(s, o) for s, o in pairs if os.path.normcase(str(s)) not in thumbs]
    logger.info(f"{len(pairs) - len(kept)} thumbnail or IR mask page(s) of split TIFFs skipped: "
                f"a derivative is made of the photo, not of the preview its TIFF "
                f"carried.")
    return kept


def _is_derivative() -> bool:
    """True when this run shapes output pixels: resize and/or sharpen.

    Such an output is a DERIVATIVE: it never replaces or deletes its source,
    never proves the master is archived, and carries
    jxlphoto-derived:<recipe> instead of the jxlphoto-src pair.
    """
    return bool(RESIZE_MODE or SHARPEN != "none")


def _derivative_output() -> bool:
    """A JXL decode of this run writes a DERIVATIVE: resized, sharpened, or
    colour-converted (--icc-profile/--to-srgb). Since #691 a colour-converted
    copy carries jxlphoto-derived and never the master's jxlphoto-src/srcsum:
    an sRGB 16-bit PNG of a ProPhoto master used to carry them, and a later
    `--decode --format png --delete-source --delete-skipped` run took it for
    the master's copy and deleted the master (Fable's sweep). The
    recompressor's --output-icc has always been one. Pixels are not touched:
    the decode pipeline still reads _is_derivative() (resize/sharpening)."""
    return _is_derivative() or _COLOUR_DERIVATIVE


def _output_icc_label(output_icc):
    """The label of an --icc-profile target: sRGB, icc-<md5[:12]>, or None.

    Same spelling the recompressor's _resolve_output_icc produces, so a label
    written by one script is recognized by the other.
    """
    if not output_icc:
        return None
    if output_icc in ("sRGB", "AdobeRGB"):
        return output_icc
    try:
        data = Path(output_icc).read_bytes()
        return "icc-" + hashlib.md5(data).hexdigest()[:12]
    except OSError:
        return "icc-" + Path(output_icc).stem


def _master_bits(jxl_path: Path):
    """The bit depth of what a master was made of: its jxlphoto-depth mark
    (the TIFF's BitsPerSample), else the codestream header's integer depth
    (_header_image_info); None when neither can tell."""
    try:
        _creator, tokens = _read_creator_and_relation(jxl_path)
    except Exception:
        tokens = []
    for t in tokens:
        if t.startswith(DEPTH_PREFIX):
            try:
                return int(t[len(DEPTH_PREFIX):])
            except ValueError:
                break
    info = _common._header_image_info(jxl_path)
    if info and not info["float"]:
        return info["bits"]
    return None


def _png_output_depth(jxl_path: Path, bit_depth: int) -> int:
    """The depth of this file's PNG (the owner's decision #25): the run's
    `bit_depth` when --bit-depth was typed; else 8 for a master of 8 bits or
    fewer (round 123, the checker's N-7: a PNG with sBIT 5/6/5 gives a 6-bit
    JXL, and its 8-bit PNG comes back as it was, bKGD included) and
    PNG_DEFAULT_BIT_DEPTH (the ceiling) for any other, or when the master's
    depth cannot be told."""
    if not _PNG_DEPTH_FROM_MASTER:
        return bit_depth
    bits = _master_bits(jxl_path)
    return 8 if bits is not None and bits <= 8 else PNG_DEFAULT_BIT_DEPTH


def _current_derived_label(output_icc, png_bits=None, grey=False) -> str:
    """The recipe this run writes: _derived_label (the one the recompressor
    uses too) plus, for a JPEG, its quality (`/q70`, v2.25.0) and `/upright`
    when JPEG_ORIENTATION is not the default; for a PNG, its depth (`/b8`,
    `/b16`: `png_bits`, 2.31.1-dev10, A-065). `grey`: a grey master the run
    did not colour-convert (it never is) carries GREY_LABEL in place of the
    target's name (A-109): "sRGB" said a conversion that never happened."""
    icc_label = GREY_LABEL if (grey and output_icc) else _output_icc_label(output_icc)
    label = _derived_label(icc_label, RESIZE_MODE, RESIZE_VALUE, ALLOW_UPSCALE, SHARPEN)
    if LABEL_QUALITY:
        label += f"/q{LABEL_QUALITY}"
        if JPEG_ORIENTATION == "upright":
            label += "/upright"
    if png_bits:
        label += f"/b{int(png_bits)}"
    return label


# The parts at the end of a label that are compared only when BOTH labels
# carry them (_recipe_changed): the JPEG quality (v2.25.0), the PNG depth and
# the upright JPEG (2.31.1-dev10, A-065) — a label written before a part
# existed never redoes a derivative for it.
_LABEL_TAIL_RE = re.compile(r"/(q\d+|b\d+|upright)$")
GREY_LABEL = _common.GREY_LABEL


def _label_parts(label: str):
    """(base, {"q": "q70", "b": "b8", "upright": "upright"}) of a label."""
    base, parts = label, {}
    while True:
        m = _LABEL_TAIL_RE.search(base)
        if not m:
            return base, parts
        part = m.group(1)
        parts.setdefault("upright" if part == "upright" else part[0], part)
        base = base[:m.start()]


def _recipe_changed(stored: str, wanted: str, icc_label=None) -> bool:
    """Does an existing derivative's recorded recipe ask for a new one?
    A different colour/size/sharpening always does; a different JPEG
    quality, PNG depth or orientation does too — compared only when both
    labels carry it: the quality a label written before v2.25.0 was made
    with is unknown, and so is the depth or the orientation of one written
    before 2.31.1-dev10, so an update never redoes every existing export. A
    grey master's label (GREY_LABEL: never converted) matches any colour
    target of the run (`icc_label`, its name in the wanted label)."""
    if stored == wanted:
        return False
    s_base, s_parts = _label_parts(stored)
    w_base, w_parts = _label_parts(wanted)
    if s_base != w_base and not _common._grey_recipe_equal(s_base, w_base, icc_label):
        return True
    return any(s_parts[k] != w_parts[k] for k in s_parts if k in w_parts)


def _check_derivative_targets(pairs, output_icc, dry_run=False):
    """(kept_pairs, refused) for a resize/sharpened run.

    An existing output that is one of our derivatives with the CURRENT recipe
    is left to the skip logic; a derivative with a DIFFERENT recipe is
    re-derived; an existing file that is NOT a derivative (or whose markers
    cannot be read) is refused — a JPEG the user exported themselves must
    never be silently overwritten, and a derived output must never be used to
    prove the master is archived. Returns refused as [(src, out, why)] like
    _provenance_filter.
    """
    if not (_is_derivative() or output_icc):
        return pairs, []
    existing = [(s, o) for s, o in pairs if _path_state(o) != _PATH_ABSENT]
    if not existing:
        return pairs, []
    labels = _read_derived_markers_batch([o for _s, o in existing])
    wanted = _current_derived_label(output_icc, png_bits=LABEL_BITS)
    # Review S7: a colour-only run (no resize, no sharpening) over an existing
    # output with no derived label whose marks name THIS source — what an
    # older version wrote with the same command, but also a faithful export of
    # this master and the user's retouch of it, which nothing tells apart. It
    # used to be refused on every re-run; it is left to the skip logic, as
    # before #691 (second review M1: forced, it overwrote such files without
    # --overwrite): SKIP, and --overwrite or --sync remake it.
    colour_only = bool(output_icc) and not _is_derivative()
    # None = read, no label (False = could not be read: refused as before).
    _unlabelled = [o for _s, o in existing if labels.get(str(o), False) is None]
    marks = (_read_source_markers_batch(_unlabelled)
             if colour_only and _unlabelled else {})
    refused, refused_keys = [], set()
    for s, o in existing:
        lab = labels.get(str(o), False)
        info = marks.get(str(o))
        if (lab is None and info and not info.get("unread")
                and _provenance_ok(info, s, PROVENANCE_CHECK)):
            logger.debug(f" an earlier export of this source without the derivative "
                         f"mark (#691): left to the skip logic | {s.name}")
            continue
        if lab is False or lab is None:
            why = (f"an existing file at the destination is not a derivative of "
                   f"this run (wanted jxlphoto-derived:{wanted}) — refusing to "
                   f"overwrite what may be a user export")
            refused.append((s, o, why))
            refused_keys.add(os.path.normcase(str(o)))
            if dry_run:
                logger.info(f" DRY | would REFUSE | {s.name} | {why}")
            else:
                logger.error(f"REFUSED | {s.name} | {why}")
        elif _recipe_changed(lab, wanted, _output_icc_label(output_icc)):
            _FORCE_REDERIVE.add(os.path.normcase(str(o)))
            logger.info(f" derivative recipe changed ({lab} -> {wanted}): "
                        f"re-deriving | {s.name}")
    if refused_keys:
        pairs = [(s, o) for s, o in pairs
                 if os.path.normcase(str(o)) not in refused_keys]
    return pairs, refused


def _derivative_metadata_args(jxl_path: Path, label: str, size) -> list:
    """exiftool lines that turn the copied metadata into a derivative's.

    dc:Relation: drop jxlphoto-src/srcsum (trap A7: a resized JPEG must never
    prove the master is archived) and any old jxlphoto-derived, keep everything
    else, add the current recipe's label. When the output was resized, the
    EXIF/XMP pixel dimensions copied from the master are corrected to the
    output's own (the XMP pair only when the source carried it).

    The dc:Relation CLEAR is a separate invocation on purpose: with `=` and
    `+=` for the same list tag in ONE exiftool call, exiftool 13.59 ignores
    the clear when the target already carries a dc:Relation (verified
    2026-09-25) — the master's jxlphoto-src survived onto the derivative.
    """
    _creator, tokens = _read_creator_and_relation(jxl_path)
    # ICC_PROFILE_PREFIX too: a delivered JPEG/PNG has its profile in the
    # normal place (_copy_metadata strips the copied token the same way).
    # TIFFTAG_PREFIX: only a JXL -> TIFF decode reads those.
    # PIXSUM_PREFIX (L2): the tokens are re-added from the MASTER after the
    # clear; a stale pixel record must not come back.
    # CODESUM_PREFIX (round 115): the master's integrity record names ITS
    # codestream; a JPEG/PNG carries none.
    drop = (SRC_PREFIX, SRCSUM_PREFIX, _common.STAMPED_PREFIX, _common.ONLY_PREFIX, _common.WAS_PREFIX,
            DERIVED_XMP_PREFIX, ICC_PROFILE_PREFIX,
            ORIENTATION_PREFIX, TIFFTAG_PREFIX, DROPPEDPAGE_PREFIX, PIXSUM_PREFIX,
            CODESUM_PREFIX, _common.TAGBOX_PREFIX, LEFTOUT_PREFIX) + _PNG_CHUNK_TOKEN_PREFIXES
    if _extrasamples_not_alpha(tokens):
        # D3 (rc6): _output_magick_args left that channel (a scanner's IR) out.
        drop = drop + (_common._EXTRASAMPLES_TOKEN,)
    keep = [t for t in tokens if t and not t.startswith(drop)]
    lines = ["-XMP-dc:Relation+=" + _argfile_safe(t) for t in keep]
    lines.append("-XMP-dc:Relation+=" + DERIVED_XMP_PREFIX + label)
    if size:
        lines += _resized_dimension_lines(jxl_path, size)
    return lines


_extrasamples_not_alpha = _common._extrasamples_not_alpha
_split_page_tokens = _common._split_page_tokens


def _master_has_ir_channel(jxl_path: Path) -> bool:
    """Does the master's jxlphoto-extrasamples say its extra channel is NOT
    alpha (TIFF ExtraSamples 0: a scanner's IR)? Read with the cached
    _read_creator_and_relation, which raises when it cannot read: a derivative
    whose markers cannot be read is not produced (its profile is read the same
    way)."""
    return _extrasamples_not_alpha(_read_creator_and_relation(jxl_path)[1])


def _output_magick_args(jxl_path: Path, tmp_png: Path, tmp_dir: Path,
                        output_icc, bit_depth: int, quality: int,
                        is_png: bool, float_src=None, unrotate=None,
                        image=None) -> tuple:
    """(magick args, size|None, grey, converted) for the derivative/ICC pass.

    Order validated in the plan: source profile -> target conversion ->
    Lanczos resize -> Lab sharpening -> output-profile re-assign (B2) ->
    depth/quality.

    float_src: (pfm_path, float_icc_path, orig_icc_path) when djxl decoded a
    lossy ICC-blob file to LINEAR sRGB (linear grey for a grey file, which
    goes back to its own grey profile). The magick INPUT is the float PFM
    (tmp_png only still provides size/grey detection), the source profile is
    djxl's own (assigned explicitly — the PFM carries none), and WITHOUT an
    output_icc the pixels are CONVERTED to the original ICC (re-assigning
    linear sRGB would leave the master's space).

    image: (width, height, grey) of pixels decoded into memory
    (_decode_in_memory_for_magick, #680) — there is no tmp_png then, and the
    master carries its ICC in XMP, so _source_profile_args never opens one.
    """
    grey = image[2] if image is not None else _png_is_grayscale(tmp_png)
    derivative = _is_derivative()
    # A scanner's IR channel (jxlphoto-extrasamples: not alpha; JPEG XL stores
    # it as alpha) takes no part in a derivative — resized, sharpened or
    # colour-converted (output_icc is set only for those, #691): Lanczos
    # weighted the colour by it (red, not purple) and a PNG copy came out RGBA
    # with the IR as its transparency (rc6, Fable's second sweep D3). The
    # recompressor's derivatives leave it out since #695; a faithful decode
    # keeps the JXL's channels. _derivative_metadata_args drops the marker.
    args = (["-alpha", "off"]
            if (derivative or output_icc) and _master_has_ir_channel(jxl_path) else [])
    converted = bool(output_icc) and not grey
    src_profile = None
    if grey:
        # A grey image takes no profile step below (it is never colour-
        # converted), so nothing removed what ImageMagick read from djxl's PNG
        # besides an ICC: the master's EXIF and XMP (its `Raw profile`
        # chunks). A master's XMP is larger than a JPEG's 64 KB APP1 segment;
        # ImageMagick wrote it broken, every later exiftool write to the file
        # was ignored, and the derivative kept the master's src/srcsum
        # without a `jxlphoto-derived` (#672). The metadata is copied from the
        # master afterwards (_copy_metadata), as for RGB.
        args += ["+profile", "!icc,*"]
    if grey and float_src is not None:
        # Grey master with a table-curve grey profile: djxl returned LINEAR
        # grey. Grey is never colour-converted, so go back to the file's own
        # grey profile (the caller hands djxl's --orig_icc_out here).
        _pfm, float_icc, orig_target = float_src
        args += ["-profile", str(float_icc), "-intent", "Relative",
                 "-black-point-compensation", "-profile", str(orig_target)]
    elif not grey:
        if float_src is not None:
            _pfm, float_icc, orig_target = float_src
            args += ["-profile", str(float_icc)]
            src_profile = float_icc
            if output_icc:
                args += _magick_icc_args(output_icc, [], tmp_dir)
            else:
                args += ["-intent", "Relative", "-black-point-compensation",
                         "-profile", str(orig_target)]
                src_profile = orig_target
        else:
            src_args, src_profile = _source_profile_args(jxl_path, tmp_png, tmp_dir)
            args += src_args
            if output_icc:
                args += _magick_icc_args(output_icc, [], tmp_dir)
    size = None
    if derivative and RESIZE_MODE:
        w, h = (image[0], image[1]) if image is not None else _png_size(tmp_png)
        geom = _resize_geometry(w, h, RESIZE_MODE, RESIZE_VALUE, ALLOW_UPSCALE)
        if geom:
            args += ["-filter", "Lanczos", "-resize", f"{geom[0]}x{geom[1]}!"]
            size = geom
        else:
            logger.info(f"  Already smaller than the target — kept at "
                        f"{w}×{h} | {jxl_path.name}")
    if derivative:
        sharp = _sharpen_args(SHARPEN, SHARPEN_SIGMA, SHARPEN_GAIN,
                              SHARPEN_THRESHOLD, grey=grey)
        args += sharp
        if sharp and not grey:
            # B2: `-colorspace Lab ... -colorspace sRGB` drops the ICC profile;
            # re-assign the profile that describes the (converted) pixels.
            if output_icc:
                args += _magick_icc_args(output_icc, [], tmp_dir)
            elif src_profile is not None:
                args += ["-profile", str(src_profile)]
    if unrotate:
        # JPEG_ORIENTATION = "original": back into the order the JPEG stored
        # the pixels in, after every colour and size step. A resized output's
        # width and height swap with it for the quarter turns.
        args += _UNROTATE_MAGICK[unrotate]
        if size and unrotate >= 5:
            size = (size[1], size[0])
    args += ["-depth", str(bit_depth)]
    if not is_png:
        args += ["-quality", str(quality)]
        if unrotate and not derivative and not output_icc:
            # This file took the ImageMagick route only to be turned back; djxl,
            # which would have written it, keeps 4:4:4 at every quality, while
            # ImageMagick drops to 4:2:0 below quality 90 (measured: 2
            # ssimulacra2 points lower).
            args += ["-sampling-factor", "4:4:4"]
    return args, size, grey, converted


def _icc_args_for(png_path: Path, output_icc: str, extra: list) -> list:
    """Colour args for one decoded intermediate, skipping the profile on grey.

    An RGB ICC on a single-channel image is malformed: PNG requires the iCCP
    profile's data colour space to match the colour type, so libpng warns
    ("RGB color space not permitted on grayscale PNG") on every read, and a
    1-component JPEG carrying an sRGB profile is wrong in the same way.
    ImageMagick attaches it without converting the image, so the caller has to
    decide.

    Nothing is converted to RGB to make the profile fit: a grey image has no
    gamut to map, and widening it would triple every film-scan IR page. The
    encoder learned this first — it does not apply an inherited RGB ICC to a
    grayscale page either.
    """
    if _png_is_grayscale(png_path):
        logger.info(f"  >Grayscale image: skipping the ICC conversion "
                    f"({png_path.name} has no colour to map, and an RGB profile "
                    f"on a single-channel file is invalid)")
        return list(extra)
    return _magick_icc_args(output_icc, extra, png_path.parent)


def decode_to_image(jxl_path: Path, write_path: Path, final_path: Path,
                    quality: int, fmt: str, bit_depth: int,
                    output_icc: str, use_ram: bool, reconvert_val: bool, smart: bool) -> tuple:
    """Convert JXL to JPEG or PNG."""
    _note_handled([(jxl_path, final_path)])         # round 126: the list's folder
    # The pool submits every task up front, so a run that has given up cannot
    # stop scheduling — it stops HERE instead. Queued files return untouched
    # and are reported as "not attempted", never as errors.
    _why = _aborted()
    if _why:
        return (str(jxl_path), "aborted", _why, None)

    # Use should_process for consistent logic. An existing derivative whose
    # recorded recipe names another one is re-derived even without
    # --overwrite (the planner put it in _FORCE_REDERIVE).
    _forced = os.path.normcase(str(final_path)) in _FORCE_REDERIVE
    if not _forced and not should_process(jxl_path, final_path, smart, reconvert_val):
        n, total = next_count()
        if smart:
            logger.info(f"[{n}/{total}] SKIP (up to date) | {jxl_path.name}")
        else:
            logger.info(f"[{n}/{total}] SKIP (exists) | {jxl_path.name}")
        return (str(jxl_path), "skipped", str(final_path), None)
    
    overwritten, _unreadable = _existing_output_or_error(jxl_path, final_path)
    if _unreadable:
        return _unreadable
    _replaces_edited = False
    _replaces_unchecked = False
    if overwritten:
        # L2: the marks survive a retouch, the image data does not. --overwrite
        # says "replace it anyway", as for a decoded TIFF — never silently
        # (Q1, the owner's call): a WARNING when it is replaced, and the
        # run's end names it again.
        _edited = _export_edited(final_path)
        if _edited and not reconvert_val:
            n, total = next_count()
            _why = (f"refused: the existing {final_path.name} {_edited}. Move or rename "
                    f"it, or re-run with --overwrite to replace it anyway")
            logger.error(f"[{n}/{total}] REFUSED | {jxl_path.name} | {_why}")
            return (str(jxl_path), "error", _why, None)
        _replaces_edited = _edited == _EXPORT_EDITED_WHY
        # A record that could not be read or compared: maybe an edited file,
        # maybe not — said in its own words, never silently (S1 of the review).
        _replaces_unchecked = bool(_edited) and not _replaces_edited
    # Initialized before the try so the except handler can never hit an
    # unbound variable (e.g. if mkdir itself raises).
    output_dirty = False
    # Never write under the final name without staging (see
    # encode_one_transcode): uuid temp beside the final + atomic os.replace
    # after the integrity check. ".tmp" suffix per the item-26 rule: no
    # orphan beside the final is adoptable as real input. Because djxl and
    # magick both infer the output format from the file EXTENSION, the ".tmp"
    # name cannot be handed to them directly: the codec branches below
    # translate it back with --output_format (djxl) / an explicit format
    # (magick - png|jpeg), and "direct" djxl-to-JPEG goes through the
    # --output_format=jpeg flag.
    _promote_local = write_path == final_path
    if _promote_local:
        write_path = final_path.parent / f"{uuid.uuid4().hex}_{final_path.name}.tmp"
    actual_out = write_path
    _pre_identity = _capture_output_identity(write_path, final_path)

    try:
        write_path.parent.mkdir(parents=True, exist_ok=True)

        is_png = (fmt == "png")
        if is_png:
            # The owner's decision #25: no --bit-depth typed, the master's
            # depth (8 bits for an 8-bit master), PNG_DEFAULT_BIT_DEPTH the
            # ceiling. An 8-bit PNG still never deletes its JXL (#600).
            bit_depth = _png_output_depth(jxl_path, bit_depth)
        # NOTE: the JPEG+16-bit -> PNG switch happens in the CALLERS
        # (cmd_convert / _process_file_group) before output pairs are built,
        # so staging and final paths always agree. A runtime switch here would
        # make should_process consult the wrong extension (dead code, removed).

        # The beside-final temp ends in ".tmp" (item 26), which djxl/magick
        # cannot map to a format by extension. djxl gets --output_format
        # (_fmt_flag) on the direct branches; magick gets an explicit
        # "jpg:"/"png:" prefix on the output (it otherwise falls back to the
        # INPUT's format for an unknown extension, which would write PNG
        # bytes into a JPEG deliverable). With staging the extension is real
        # and the explicit spec is a harmless no-op.
        _fmt_flag = "--output_format=png" if is_png else "--output_format=jpeg"

        # Round 115 (U-04): nothing is decoded from a JXL whose codestream is
        # not the one its integrity record names (a bit changed in a lossless
        # codestream can decode with exit 0 and other pixels), nor from one
        # that cannot be checked; an existing export stays as it is.
        _cs_why = _codesum_refusal(jxl_path)
        if _cs_why:
            raise RuntimeError(f"{_cs_why} -- nothing decoded from it")

        derivative = _is_derivative()
        # The output's MARKS: a colour-converted copy is a derivative too
        # (#691) — jxlphoto-derived, never the master's src/srcsum. The
        # pixel pipeline below keeps reading `derivative` (resize/sharpen).
        marks_derivative = derivative or bool(output_icc)
        if output_icc and not MAGICK_AVAILABLE:
            # Fail loudly: silently keeping the embedded ICC would deliver
            # files in the wrong color space while the log says "converting".
            # (Before output_dirty is set: a pre-existing output is NOT touched.)
            raise RuntimeError(
                "ICC conversion requested but ImageMagick (magick) is not in PATH. "
                "Install ImageMagick or drop --icc-profile/--to-srgb.")
        if derivative and not MAGICK_AVAILABLE:
            raise RuntimeError(
                "--resize-*/--sharpen need ImageMagick (magick) in PATH. "
                "Install ImageMagick or drop the resize/sharpening flags.")
        # A-038: ImageMagick takes the first frame of an animation; a
        # derivative (resized, sharpened, colour-converted) would be an image
        # of one frame. Refused before anything is written.
        if marks_derivative and _jxl_is_animation(jxl_path):
            raise RuntimeError(_common._ANIMATION_DERIVATIVE_MSG)

        # JPEG_ORIENTATION = "original": a JXL whose photo was a rotated JPEG
        # gives the JPEG its stored pixel order and its EXIF Orientation back.
        _unrot = None
        if not is_png and JPEG_ORIENTATION == "original":
            _unrot = _stored_orientation(jxl_path)
            if _unrot and not MAGICK_AVAILABLE:
                if "no-magick-orientation" not in _JXLINFO_NOTES:
                    _JXLINFO_NOTES.add("no-magick-orientation")
                    logger.warning("ImageMagick (magick) is not in PATH: a JPEG made "
                                   "from a JXL of a rotated JPEG comes out upright, "
                                   "with Orientation 1, instead of in its original "
                                   "orientation")
                _unrot = None

        # From here on, a tool writes to actual_out; on failure the partial
        # output must be removed (see except below).
        output_dirty = True

        # Resize/sharpening (and every ICC conversion) needs pixels in an
        # intermediate: ONE magick branch for PNG and JPEG. The intermediate is
        # decoded at 16 bits whenever the pixels will be resized, sharpened,
        # turned or colour-converted — the final --bit-depth is applied at the
        # end of the chain.
        size = None
        # A grey image a colour conversion was asked for: never converted
        # (_output_magick_args), so its label does not name the target (A-109).
        _grey_kept = [False]

        def _via_magick():
            """The ImageMagick pipeline (colour conversion, derivative, and
            the lossy ICC-blob decode of #568); returns the derivative size."""
            size = None
            with tempfile.TemporaryDirectory(dir=TEMP_DIR) as tmp:
                tmp_png = Path(tmp) / "tmp.png"
                # A colour conversion too (A-025, the owner's decision #19):
                # converted from an 8-bit decode in the master's space, an
                # 8-bit export came out up to 19 levels off. The output depth
                # is applied at the end of the chain (-depth).
                _decode_bits = 16 if (derivative or _unrot or output_icc) else bit_depth
                icc_args, out_icc, orig_icc = _djxl_icc_args(Path(tmp))
                # The pixels in memory when nothing needs the PNG (#680) — a
                # 16-bit decode only (djxl's PAM keeps the file's depth): since
                # A-025 that is every derivative, turn and colour conversion;
                # what is left for the PNG is the 8-bit decode of a lossy
                # ICC-blob file with none of them (#568).
                mem = (None if is_png or _decode_bits != 16 else
                       _decode_in_memory_for_magick(jxl_path, _decode_bits, icc_args,
                                                    out_icc, orig_icc))
                if mem is None:
                    r = _run_captured(["djxl", str(jxl_path), str(tmp_png), f"--bits_per_sample={_decode_bits}"] + icc_args, CODEC_TIMEOUT)
                    if r.returncode != 0:
                        raise RuntimeError(f"djxl: {_stderr_tail(r.stderr)}")
                # A lossy JXL carrying a whole ICC blob decodes to LINEAR
                # sRGB, not to the file's own space: the intermediate must
                # be the float PFM with djxl's own profile assigned, never
                # the PNG labelled with the XMP ICC. (The memory route is
                # only taken for pixels in the file's own space.)
                float_src = None
                magick_in = tmp_png
                if mem is None and _decoded_in_original_space(out_icc, orig_icc) is False:
                    if _png_has_alpha(tmp_png):
                        # The float PFM has no alpha, and alpha is not
                        # colour-managed: merging it back through the
                        # recipe is not implemented. Fail closed rather
                        # than silently dropping the channel.
                        raise RuntimeError(
                            "lossy ICC blob with an alpha channel: the "
                            "correct decode goes through a float PFM, which "
                            "has no alpha — refusing to convert")
                    pfm_path = Path(tmp) / "dec.pfm"
                    float_icc = Path(tmp) / "float_out.icc"
                    r = _run_captured(["djxl", str(jxl_path), str(pfm_path),
                                       f"--icc_out={float_icc}"],
                                      CODEC_TIMEOUT)
                    if r.returncode != 0:
                        raise RuntimeError(f"djxl: {_stderr_tail(r.stderr)}")
                    creator, _tokens = _read_creator_and_relation(jxl_path)
                    # Grey: djxl's own original profile, always single-
                    # channel (an XMP ICC could be RGB).
                    _xmp_icc = (None if _png_is_grayscale(tmp_png)
                                else _carried_icc(creator, _tokens))
                    if _xmp_icc:
                        orig_target = Path(tmp) / "orig_target.icc"
                        orig_target.write_bytes(_xmp_icc)
                    else:
                        orig_target = orig_icc
                    if not output_icc and _icc_a2b_only(orig_target.read_bytes()):
                        # A "keep" result must go back INTO the master's
                        # profile; one with A2B tables and no B2A (a scanner
                        # profile) cannot be a faithful target (R1, 27 dB).
                        raise RuntimeError(
                            "this lossy file stores an ICC blob whose profile has "
                            "A2B tables but no B2A (an input/scanner profile): "
                            "nothing can convert its pixels back INTO that "
                            "profile faithfully — convert to a working space "
                            "instead (--to-srgb / --icc-profile)")
                    float_src = (pfm_path, float_icc, orig_target)
                    magick_in = pfm_path
                    logger.info(f"  >ICC blob in a lossy file: converting from "
                                f"the float decode (djxl's linear output), not "
                                f"from the XMP-labelled PNG | {jxl_path.name}")
                magick_output, size, grey, _converted = _output_magick_args(
                    jxl_path, tmp_png, Path(tmp), output_icc, bit_depth,
                    quality, is_png, float_src=float_src, unrotate=_unrot,
                    image=None if mem is None else mem[2])
                logger.debug(f"Using ICC/derivative pipeline: {magick_output[:3]}")
                # ImageMagick writes into this short temp folder, and Python
                # moves the file beside the final name (rc8, Fable's S1): it
                # cannot open an output path of 260 characters or more, and
                # the temp beside the final is 37 longer than the final (an
                # output path of 223 failed). Same bytes as before (measured):
                # the explicit format prefix, not the name, picks the writer.
                _magick_file = Path(tmp) / ("out.png" if is_png else "out.jpg")
                _magick_out = ("png:" if is_png else "jpg:") + _magick_out_path(_magick_file)
                if mem is None:
                    r = _run_captured(["magick", str(magick_in)] + magick_output
                                      + (_MAGICK_KEEP_ICCP + _MAGICK_PNG_NO_DATE   # #635
                                         if is_png else [])
                                      + [_magick_out], CODEC_TIMEOUT)
                else:
                    r = _run_captured(["magick"] + mem[0] + magick_output + [_magick_out],
                                      CODEC_TIMEOUT, input=mem[1])
                    mem = None          # the pixels are ImageMagick's now
                if r.returncode != 0:
                    raise RuntimeError(f"magick: {_stderr_tail(r.stderr)}")
                shutil.move(str(_magick_file), str(actual_out))
                if not grey:
                    _verify_profile_in_output(actual_out, is_png=is_png)
                else:
                    # A-109: a grey output keeps the grey profile the master
                    # carries, as the direct decode does (#568); the colour
                    # step above removed it (+profile "!icc,*", #672).
                    _relabel_with_carried_icc(jxl_path, actual_out, is_png)
                    _grey_kept[0] = bool(output_icc)
            return size

        _djxl_wrote_it = False
        if (output_icc and MAGICK_AVAILABLE) or derivative or _unrot:
            size = _via_magick()
        else:
            _djxl_wrote_it = True
            # Direct djxl to PNG/JPG (explicit format: the temp may end in
            # .tmp). The same call reports which colour space djxl decoded to
            # and what the file's own is (#568).
            with tempfile.TemporaryDirectory(dir=TEMP_DIR) as _itmp:
                icc_args, out_icc, orig_icc = _djxl_icc_args(Path(_itmp))
                if is_png:
                    cmd = (["djxl", _fmt_flag] + icc_args
                           + [str(jxl_path), str(actual_out),
                              f"--bits_per_sample={bit_depth}"])
                else:
                    cmd = (["djxl", _fmt_flag, f"--jpeg_quality={quality}"] + icc_args
                           + [str(jxl_path), str(actual_out)])
                r = _run_captured(cmd, CODEC_TIMEOUT)
                if r.returncode != 0:
                    raise RuntimeError(f"djxl: {_stderr_tail(r.stderr)}")
                _space = _decoded_in_original_space(out_icc, orig_icc)
            if _space is False:
                # A lossy JXL carrying a whole ICC blob: djxl's direct output
                # is not in the file's own space, and labelling it with the
                # original profile would be wrong colour. Convert it back from
                # the float decode, like an --icc-profile run does.
                if not MAGICK_AVAILABLE:
                    raise RuntimeError(
                        "this lossy JXL stores an ICC blob: djxl's direct output is "
                        "not in the file's own colour space, and the conversion "
                        "needs ImageMagick (magick) in PATH")
                logger.info(f"  >ICC blob in a lossy file: converting through "
                            f"ImageMagick instead of djxl's direct output | "
                            f"{jxl_path.name}")
                size = _via_magick()
                _djxl_wrote_it = False
            elif _space is True:
                # The pixels are in the file's own space; the profile that
                # describes them is the one the master carries in XMP. A
                # master whose encode skipped the iCCP (cautious/heuristic/
                # skip) has its pixels tagged sRGB in the codestream, and the
                # output was labelled sRGB — wrong colour, and the token
                # holding the real profile is stripped below.
                _relabel_with_carried_icc(jxl_path, actual_out, is_png)
            else:
                logger.debug(f"djxl did not report the colour spaces — output "
                             f"kept as decoded | {jxl_path.name}")

        # Preserve the EXIF/XMP metadata of the JXL. A derivative gets the
        # provenance markers REMOVED in the same breath (trap A7: a 2048 px
        # JPEG must never prove the master is archived, or a later
        # --delete-source --delete-skipped run would unlink the master).
        # Round 121: what the codec wrote of them goes first, always (#630:
        # djxl's EXIF/XMP in non-standard PNG chunks; #631: a malformed EXIF
        # carried into a JPEG as a block) -- the JXL's own EXIF block, as
        # stored, and its XMP block replace them (_copy_metadata).
        if is_png:
            _drop_djxl_png_profiles(actual_out)
            # Round 123 (U-16): a faithful export of a JXL made from a PNG
            # gets that PNG's chunks back (its tokens), and loses the colour
            # chunks djxl wrote that the PNG did not have. Before the
            # metadata copy: ExifTool keeps these chunks.
            if not marks_derivative:
                _restore_png_chunks(jxl_path, actual_out)
        else:
            _drop_jpeg_codec_metadata(actual_out)
        # A-036: a JPEG turned back into its stored order keeps the copied
        # thumbnail and dimensions (they describe that order).
        _copy_kw = {"upright": False} if _unrot else {}
        # The pixels were put back in their stored order: so is the tag
        # (_copy_metadata's reset leaves it at 1; this edit, made after it on
        # the block, wins).
        _orient = ([f"-IFD0:Orientation#={_unrot}", "-XMP-tiff:Orientation="]
                   if _unrot else [])
        if not size:
            # A resized output writes its own sizes (_resized_dimension_lines,
            # already in the stored order): the swap here is read from the
            # master's tags, its full size, and would be written over them
            # (second review of R7).
            _orient += _stored_size_args(jxl_path, _unrot, actual_out)
        if output_icc:
            # #637: the copied InteropIndex names the SOURCE's DCF colour
            # space; a converted output is in another one.
            _orient += list(_INTEROP_CLEAR_ARGS)
        if marks_derivative:
            _dlabel = _current_derived_label(output_icc,
                                             png_bits=bit_depth if is_png else None,
                                             grey=_grey_kept[0])

            def _derivative_clear():
                # Separate CLEAR invocation (see _derivative_metadata_args):
                # the copied jxlphoto-src must not survive `=` + `+=` in one
                # call. Before the last command, which holds the EXIF block.
                rc = _run_exiftool_argfile(
                    ["-overwrite_original", "-XMP-dc:Relation=", str(actual_out)],
                    timeout=EXIFTOOL_TIMEOUT)
                if rc.returncode != 0:
                    raise RuntimeError(f"derivative metadata clear: {_stderr_tail(rc.stderr)}")

            _copy_metadata(
                jxl_path, actual_out,
                extra=_derivative_metadata_args(jxl_path, _dlabel, size) + _orient,
                before_final=_derivative_clear,
                final_lines=lambda: (
                    _export_pixsum_lines(actual_out)
                    + _history_args("derived", jxl_path, actual_out, codec="djxl")),
                name=final_path.name, **_copy_kw)
        else:
            # An ERROR for the file when it fails (#571).
            _copy_metadata(
                jxl_path, actual_out, extra=_orient,
                final_lines=lambda: (
                    _inherited_marker_removal_lines(actual_out)
                    + _provenance_marker_args(jxl_path)
                    + _export_pixsum_lines(actual_out)
                    + _history_args("converted", jxl_path, actual_out, codec="djxl")),
                name=final_path.name, **_copy_kw)

        # Validate EVERY successful output (rc=0 does not guarantee a
        # well-formed file).
        if not _verify_file_integrity(actual_out):
            raise RuntimeError("decode returned 0 but the output failed the integrity check")
        # Round 117 (U-29): what the export carries of its JXL, tag by tag:
        # one INFO line. Round 124 (D-5): an unexpected difference raises
        # (_MetadataMismatch, the file's error); one the route reports holds
        # the JXL (a 16-bit PNG's delete gate).
        _metadata_check(jxl_path, actual_out,
                        ("jxl->png" if is_png else "jxl->jpeg")
                        + (":derived" if marks_derivative else ""),
                        name=final_path.name)

        if _promote_local:
            _swap_into_place(actual_out, final_path)

        # With staging, said when the new file is in staging: the final one is
        # replaced when its folder leaves staging (a failed promotion says so).
        if _replaces_edited:
            logger.warning(f"replaced an edited export: {final_path.name} (its pixels were "
                           f"changed after it was written)")
            _EDITED_REPLACED.append(str(final_path))
        elif _replaces_unchecked and _edited == _EXPORT_DAMAGED_WHY:
            logger.warning(f"replaced a damaged export: {final_path.name} (it failed the "
                           f"integrity check)")
        elif _replaces_unchecked:
            logger.warning(f"replaced an export whose pixel record could not be checked: "
                           f"{final_path.name} ({_edited})")
        n, total = next_count()
        if marks_derivative:
            label = f"DERIVE ({_current_derived_label(output_icc)})"
        else:
            label = "RECONVERT" if overwritten else "OK"
        logger.info(f"[{n}/{total}] {label} | {jxl_path.name} -> {final_path.name}")
        return (str(jxl_path), "reconvert" if overwritten else "ok", str(final_path), None)

    except Exception as e:
        # Remove any partial output produced by THIS run (identity-checked),
        # including an alternate-extension orphan from the bit_depth fallback —
        # but never a good pre-existing file the codec never touched.
        if output_dirty:
            for candidate in {actual_out, write_path}:
                _delete_partial_if_written(
                    candidate, final_path if candidate == actual_out else write_path,
                    _pre_identity if candidate == actual_out else None)
        n, total = next_count()
        logger.error(f"[{n}/{total}] ERROR | {jxl_path.name} | {e}")
        # Was the disk the real cause? The codec exits 0 while writing a
        # truncated file when the volume is full, so this arrives as an
        # integrity failure with nothing pointing at the drive.
        try:
            _need = jxl_path.stat().st_size
        except OSError:
            _need = 0
        _abort_if_disk_full(write_path.parent, _need)
        return (str(jxl_path), "error", str(e), None)

@_holds_staging
def process_group_convert(group_pairs: list, workers: int, direction: str,
                          quality: int, distance: float, fmt: str, bit_depth: int,
                          output_icc: str, use_ram: bool, effort: int, reconvert_val: bool,
                          use_internal_srgb: bool, smart: bool) -> list:
    use_staging = TEMP2_DIR is not None
    staging_dir = Path(TEMP2_DIR) if use_staging else None
    if use_staging:
        staging_dir.mkdir(parents=True, exist_ok=True)

    tasks = []
    for src, final_out in group_pairs:
        if use_staging:
            ext = final_out.suffix
            write_out = staging_dir / f"{uuid.uuid4().hex}_{src.stem}{ext}"
        else:
            write_out = final_out
        tasks.append((src, write_out, final_out))

    moved_finals = set()
    refused_moves = {}      # str(src) -> why (#615)
    failed_moves = set()    # str(src) (#624)
    missing_staged = {}     # str(src) -> "absent"/"unreadable" (U-27)

    def _move_dest_from_staging(dest_tasks, status_map):
        """Bulk-move one destination folder's outputs out of staging."""
        moved = 0
        for src, write_out, final_out in dest_tasks:
            status = status_map.get(str(src), "error")
            if status in ("ok", "reconvert", "overwrite"):
                _staged = _path_state(write_out)
                if _staged != _PATH_PRESENT:
                    # Round 122 (U-27): a "successful" worker whose staged
                    # output is gone is an ERROR (it was a KEEP counted as
                    # success: "0 errors", exit 0, nothing in the folder).
                    missing_staged[str(src)] = _staged
                    logger.error(f"  STAGING FILE MISSING, nothing moved | {write_out.name} "
                                 f"-> {final_out} | the staged file is {_staged}")
                    continue
                # A locked/readonly destination must not abort the whole batch:
                # the file stays in staging and is logged for manual recovery.
                _why = (_output_changed_since_planned(final_out)
                        or (_path_state(final_out) != _PATH_ABSENT
                            and _source_changed_since_planned(src)))       # A-017
                if _why:
                    refused_moves[str(src)] = _why
                    logger.error(f"  REFUSED, kept in staging | {write_out.name} -> "
                                 f"{final_out} | {_why}")
                    continue
                if _promote_from_staging(write_out, final_out, lambda p: (
                        _output_changed_since_planned(p) or _take_waiting_lines(p))):
                    _new_export_landed(final_out)
                    moved += 1
                    moved_finals.add(os.path.normcase(str(final_out)))
                    if direction == "to_jxl":
                        _file_checksums(final_out, result_by_src.get(str(src)))
                else:
                    _old_archive_back(final_out)
                    failed_moves.add(str(src))
            elif _path_state(write_out) != _PATH_ABSENT:
                # Failed conversion: do not promote a partial/corrupt file to the
                # final destination. Leave it in staging so the user can inspect.
                logger.warning(f"Staging: not promoting {write_out.name} (status={status})")
        if moved:
            logger.info(f" -> Moved {moved} file(s) from staging to {dest_tasks[0][2].parent}")

    # Filed right after each move (#556), as in process_group_transcode.
    filed = set()
    result_by_src = {}

    def _file_checksums(final_out, r):
        if r is None or r[1] not in ("ok", "reconvert") or len(r) < 4 or not r[3]:
            return
        if _file_checksum_lines(final_out, r[3], r[4] if len(r) > 4 else None):
            filed.add(os.path.normcase(str(final_out)))

    # Per-destination bookkeeping so a folder can be flushed the moment its last
    # file lands, instead of stalling the pool at every folder boundary.
    tasks_by_dest = {}
    pending_by_dest = {}
    for task in tasks:
        dest = task[2].parent
        tasks_by_dest.setdefault(dest, []).append(task)
        pending_by_dest[dest] = pending_by_dest.get(dest, 0) + 1

    results = []
    status_map = {}
    for _s, _w, _f in tasks:
        _record_source_identity(_s)      # X2: before anything reads it
    if direction == "to_jxl":
        _say_unfinished_new_exports(group_pairs)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        if direction == "to_jxl":
            futures = {ex.submit(encode_to_jxl, s, w, f, effort, distance, reconvert_val, smart): (s, w, f)
                      for s, w, f in tasks}
        else:
            futures = {ex.submit(decode_to_image, s, w, f, quality, fmt, bit_depth,
                                output_icc, use_ram, reconvert_val, smart): (s, w, f)
                       for s, w, f in tasks}
        for fut in _as_completed(futures):
            task = futures[fut]
            try:
                result = fut.result()
            except Exception as e:
                # An exception escaped the worker entirely — one bad file must
                # not kill the whole batch.
                n, total = next_count()
                logger.error(f"[{n}/{total}] ERROR | {task[0].name} | {e}")
                result = (str(task[0]), "error", str(e), None)
            results.append(result)
            status_map[result[0]] = result[1]
            result_by_src[result[0]] = result

            # Flush this destination folder once every one of its files is done.
            # Runs on the main thread (inside the as_completed loop), so no two
            # moves ever race for the same file.
            dest = task[2].parent
            pending_by_dest[dest] -= 1
            if use_staging and pending_by_dest[dest] == 0:
                _move_dest_from_staging(tasks_by_dest[dest], status_map)

    # Distribute each checksum to the folder its own output landed in, keyed
    # by the TASK (mirror of process_group_transcode; only the to_jxl encode
    # direction creates checksums). Without this, a --force-convert -d 0 run
    # with --staging left the jbrd output's provenance dead in the staging db.
    if use_staging and direction == "to_jxl":
        _stranded = 0
        for _r in results:
            if _r[1] not in ("ok", "reconvert") or len(_r) < 4 or not _r[3]:
                continue
            _final = Path(_r[2])
            # Only for outputs that actually reached their destination: a
            # checksum must never claim coverage of a file still in staging.
            if os.path.normcase(str(_final)) not in moved_finals:
                _stranded += 1
                continue
            if os.path.normcase(str(_final)) in filed:
                continue                        # filed at its move (#556)
            _file_checksum_lines(_final, _r[3], _r[4] if len(_r) > 4 else None)  # a retry
        staging_db = staging_dir / CHECKSUMS_FILENAME
        if _path_state(staging_db) == _PATH_PRESENT:
            if _stranded:
                logger.warning(
                    f"  Keeping {staging_db}: {_stranded} output(s) did not leave "
                    f"staging cleanly and their checksums live only there. Before "
                    f"the next run, put each line in its destination's "
                    f"checksums.md5 — and the file, where MOVE FAILED above says "
                    f"the folder does not hold it: a new run starts with an empty "
                    f"staging checksums.md5.")
            else:
                try:
                    staging_db.unlink()
                except OSError:
                    pass

    if refused_moves:
        results = [(r[0], "error",
                    f"REFUSED to write {Path(r[2]).name}: {refused_moves[r[0]]} — "
                    f"its output is kept in staging and the source is kept", None)
                   if r[0] in refused_moves else r for r in results]
    if failed_moves:
        # #624: an output that did not reach its folder is an error, not "ok".
        results = [(r[0], "error",
                    f"MOVE FAILED: {Path(r[2]).name} did not reach its folder cleanly "
                    f"(MOVE FAILED above says what the folder holds now) — the source "
                    f"is kept", None)
                   if r[0] in failed_moves else r for r in results]
    if missing_staged:
        # Round 122 (U-27): counted as an error like a failed move.
        results = [(r[0], "error",
                    f"STAGING FILE MISSING: the staged {Path(r[2]).name} was "
                    f"{missing_staged[r[0]]} when its folder left staging -- nothing "
                    f"reached the folder and the source is kept", None)
                   if r[0] in missing_staged else r for r in results]
    # moved_finals lets the mode-8 delete gate distinguish "this run's output
    # arrived at the final path" from a stale pre-existing file whose
    # overwrite FAILED (the gate's integrity check would otherwise certify
    # the old file and delete the source anyway).
    return results, moved_finals

def _jxls_to_copy(args):
    find = find_jxls_flat if args.mode in (0, 1) else find_jxls_recursive
    return find(args.input, copies=True)


def _convert_sources(args, direction, announce=True, read=True):
    """The files a convert run takes, its output root and its direction (a
    JPEG/PNG -> JXL run over a folder with neither falls back to its JXLs):
    moved out of cmd_convert, so _planned_sources asks the same finders
    (refactor C1). announce=False skips the walks whose files the run never
    takes and only names in a log line (the PNGs --from-jpeg leaves out, the
    JXLs of a JPEG/PNG folder): the file list is the same."""
    _common._links_begin(_G, args)
    if args.input.is_file():
        files = [args.input]
        output_root = args.output or args.input.parent
    elif direction == "to_jxl":
        jpegs = find_jpegs_flat(args.input) if args.mode in (0, 1) else find_jpegs_recursive(args.input, args)
        if announce or not getattr(args, "from_jpeg", False):
            pngs = find_pngs_flat(args.input) if args.mode in (0, 1) else find_pngs_recursive(args.input, args)
        else:
            pngs = []
        # --from-jpeg: restrict to JPEG inputs only. The wrapper's
        # "JPEG -> JXL lossy" workflow uses this so PNGs in the folder are
        # never converted (or deleted in mode 8) behind the user's back.
        if getattr(args, "from_jpeg", False):
            if pngs:
                logger.info(f"--from-jpeg: ignoring {len(pngs)} PNG file(s)")
            pngs = []
        files = jpegs + pngs
        # If no JPEGs/PNGs found, fall back to JXLs (auto-detect direction).
        # Suppressed under --from-jpeg (the direction was explicit).
        if not files and not getattr(args, "from_jpeg", False):
            jxls = _jxls_to_copy(args)
            if jxls:
                files = jxls
                direction = "from_jxl"
                if args.format is None:
                    args.format = "jpeg"
                # Same per-format defaults as the normal from_jxl branch:
                # PNG keeps 16-bit, JPEG is 8-bit (JPEG has no 16-bit).
                if args.bit_depth is None:
                    args.bit_depth = PNG_DEFAULT_BIT_DEPTH if args.format == "png" else 8
                logger.debug("Auto-detected JXL content, switching to from_jxl")
        elif direction == "to_jxl" and announce:
            # Mixed folder with --force-convert: JXLs are silently ignored
            # without this note (use auto mode for mixed content instead).
            jxls_present = _jxls_to_copy(args)
            if jxls_present:
                logger.warning(f"{len(jxls_present)} JXL file(s) present but ignored "
                               f"(JPEG/PNG -> JXL direction). Use auto mode for mixed folders.")
        output_root = args.output or args.input
    else:
        files = _jxls_to_copy(args)
        output_root = args.output or args.input
    kinds = (JXL_EXTS if direction != "to_jxl" else JPEG_EXTS if getattr(args, "from_jpeg", False)
             else JPEG_EXTS | PNG_EXTS | (JXL_EXTS if not files else frozenset()))
    files, = _without_links(args, [files], kinds, copies=True)
    if direction == "to_jxl":
        # Round 127: the originals sent earlier (_drop_sent_originals).
        files = _drop_sent_originals(files, lambda f: _planned_output(f, args, lossless=False),
                                     read=read, single=args.input.is_file())
    return files, output_root, direction


def cmd_convert(args, from_jxl: bool = True):
    """Returns (errors, cancelled)."""
    global _counter, DELETE_SOURCE
    _counter = {"done": 0, "total": 0}
    _planned_outputs.clear()        # run-scoped (#615)
    _planned_source_ids.clear()     # run-scoped (A-017)
    _FORCE_REDERIVE.clear()

    # NOTE: the --icc-profile guards live AFTER direction auto-detection
    # below (a --force-convert on a JXL folder flips from_jxl at file
    # collection; validating here would check the wrong direction).

    smart_mode = args.sync
    reconvert_explicit = args.overwrite

    # Handle DELETE_SOURCE from CLI
    if args.delete_source:
        DELETE_SOURCE = True

    log_file = setup_logger()
    _mend_cut_exports(args, not from_jxl, args.dry_run)
    if not from_jxl:                  # round 127 (m6 a: a decode sends nothing)
        _common._log_sending(_G)
    _warn_if_temp_path_long()               # R8b: only a warning
    _apply_staging_args(args)
    # A dry run runs no subprocess (the contract tests pin): the floor needs
    # `cjxl --version`, so it is resolved only when the run really encodes.
    # Real runs warn exactly as before.
    if not args.dry_run:
        _warn_distance_clamp(args.distance, _min_effective_distance("cjxl"),
                             known=_common._floor_known("cjxl"))

    # Determine direction and set defaults
    if from_jxl:
        direction = "from_jxl"
        # Default to JPEG if format not specified
        if args.format is None:
            args.format = "jpeg"
            logger.debug("Defaulting format to JPEG for JXL decode")

        # PNG default 16-bit, JPEG 8-bit
        if args.format == "png" and args.bit_depth is None:
            args.bit_depth = PNG_DEFAULT_BIT_DEPTH
            logger.info(f"PNG output: the master's depth — 8 bits for an 8-bit master, "
                        f"{PNG_DEFAULT_BIT_DEPTH} bits for the others (--bit-depth to choose)")
        elif args.bit_depth is None:
            args.bit_depth = 8
    else:
        direction = "to_jxl"
        # Leave args.bit_depth as None: it is irrelevant for JXL output, and a
        # later direction fallback (JXL folder detected) must still apply the
        # per-format defaults (PNG 16-bit / JPEG 8-bit).


    # Collect files (ICC label, op_type, and mode_str are set after this)
    files, output_root, direction = _convert_sources(args, direction)
    if not args.dry_run and direction == "to_jxl":
        _warn_if_version_unknown("cjxl")     # #694: only a run that encodes

    if not files:
        logger.warning("No input files found.")
        # See cmd_transcode: an empty run still owes the wrapper a summary.
        record_summary(ok=0, overwritten=0, skipped=0, errors=0,
                       log_file=log_file, dry_run=args.dry_run)
        return (0, False)

    # --icc-profile guards, AFTER direction auto-detection is final.
    # Decode + ICC conversion without ImageMagick would silently produce
    # unconverted files — hard fail. Encode + ICC has no conversion step —
    # warn instead of silently ignoring.
    if direction == "from_jxl" and args.icc_profile and not MAGICK_AVAILABLE:
        logger.error("--icc-profile/--to-srgb requires ImageMagick (magick) in PATH.")
        sys.exit(1)
    if direction == "from_jxl" and _is_derivative() and not MAGICK_AVAILABLE:
        logger.error("--resize-*/--sharpen require ImageMagick (magick) in PATH.")
        sys.exit(1)
    if direction == "to_jxl" and args.icc_profile:
        logger.warning("--icc-profile/--to-srgb is ignored for JPEG/PNG -> JXL encodes "
                       "(no ICC-conversion step on that pipeline).")
    if direction == "to_jxl" and _is_derivative():
        logger.warning("--resize-*/--sharpen only apply when decoding JXL "
                       "(no pixel-shaping step on the JPEG/PNG -> JXL pipeline) — "
                       "ignored for this run.")

    # JPEG does not support 16-bit. Switch format to PNG before building output
    # pairs so that staging files and final paths use the correct extension.
    if direction == "from_jxl" and (args.format or "jpeg") in ("jpeg", "jpg") and args.bit_depth == 16:
        logger.warning("JPEG output does not support 16-bit; switching to PNG")
        args.format = "png"

    # ICC label logic (after direction may have auto-changed)
    if args.icc_profile:
        icc_label = f"converting to {Path(args.icc_profile).stem}"
    elif direction == "to_jxl":
        icc_label = "preserving embedded from source"
    else:
        icc_label = "preserving embedded from JXL"

    op_type = "CONVERT lossy" if direction == "from_jxl" else "CONVERT to JXL"

    if smart_mode:
        mode_str = "smart (source newer -> reconvert)"
    elif reconvert_explicit:
        mode_str = "reconvert=ON"
    else:
        mode_str = "reconvert=OFF (skip existing)"

    _bd_label = str(args.bit_depth) if direction == "from_jxl" else "n/a"
    logger.info(f"{op_type} | Mode: {args.mode} | "
                f"Format: {args.format} | Quality: {args.quality} | "
                f"Bit depth: {_bd_label} | ICC: {icc_label} | "
                f"RAM: {args.ram} | delete_source={DELETE_SOURCE} | {mode_str} | "
                f"Staging: {TEMP2_DIR or 'disabled'} | Workers: {args.workers}")
    if args.rename_from:
        logger.info(f"Filename rename: '{args.rename_from}' -> '{args.rename_to}'")
    logger.info(f"Input: {args.input}")
    if not OVERWRITE_GUARD:
        logger.warning("Overwrite guard OFF: an existing output made from another "
                       "source path is overwritten (and logged) instead of refused.")
    _common._log_undated(_G)
    logger.info(f"Files found: {len(files)}")

    # Build pairs (the direction follows each file: JXLs are decoded, the
    # JPEGs/PNGs of a to_jxl run encoded — _planned_output)
    pairs = []
    for f in files:
        out = _planned_output(f, args, lossless=False)
        if out is None:
            continue  # Skip files outside _EXPORT for modes 6/7
        pairs.append((f, out))

    # A resized, sharpened or colour-converted copy is made of the photo, not
    # of a split TIFF's thumbnail page (#555).
    if direction == "from_jxl" and (_is_derivative() or args.icc_profile):
        pairs = _skip_thumbnail_pages(pairs, dry_run=args.dry_run)
    # A JPEG/PNG export (jxlphoto-derived) is not archived either (rc7, A4).
    if not args.input.is_file():
        pairs = _drop_derivative_pairs(pairs, args.mode,
                                       overwrite=bool(getattr(args, "overwrite", False)))

    # Progress total must reflect modes 6/7 filtering, not the raw scan
    _counter["total"] = len(pairs)
    if len(pairs) != len(files):
        logger.info(f"Planned: {len(pairs)} (filtered by mode)")

    _abort_on_duplicate_outputs(pairs)
    if not args.dry_run:
        _sweep_orphan_temps(dst for _, dst in pairs)
        _record_planned_outputs(pairs)
        _record_source_ids_at_planning(pairs)
    pairs, _refused = _provenance_filter(
        pairs, args.mode,
        output_arg=args.output, source_root=_prov_src_root(args),
        would_write=lambda s, o: (os.path.normcase(str(o)) in _FORCE_REDERIVE
                                  or should_process(s, o, smart_mode, reconvert_explicit)),
        dry_run=args.dry_run, explicit_overwrite=reconvert_explicit, workers=args.workers)
    # A-057 (2.31.1-dev11): only a decode derives: an encode ignores
    # --resize-*/--sharpen (said above), and every JPEG/PNG already archived was
    # refused "not a derivative" on every run.
    if direction == "from_jxl" and (_is_derivative() or _COLOUR_DERIVATIVE):
        # A resized, sharpened or colour-converted output is a derivative
        # (#691): never overwrite a file that is not one of ours, re-derive
        # when the recipe changed.
        pairs, _der_refused = _check_derivative_targets(
            pairs, args.icc_profile, dry_run=args.dry_run)
        if _der_refused:
            _refused = _refused + _der_refused
    if _refused or _OTHER_PHOTOS:
        _counter["total"] = len(pairs)

    if args.dry_run:
        # Same as cmd_transcode: an existing output is a SKIP in the real run
        # (should_process), not a conversion — except a derivative whose
        # recorded recipe changed, which the planner forces.
        _dry_pairs = [(f, out, (os.path.normcase(str(out)) in _FORCE_REDERIVE
                                or should_process(f, out, smart_mode, reconvert_explicit)))
                      for f, out in pairs]
        _n_skip = sum(1 for _f, _o, _go in _dry_pairs if not _go)
        _dlabel = (_current_derived_label(args.icc_profile)
                   if direction == "from_jxl" and (_is_derivative() or _COLOUR_DERIVATIVE)
                   else None)
        # L2: an existing export edited since this tool wrote it is refused
        # by the real run (unless --overwrite).
        _ed = _dry_edited_exports(_dry_pairs, reconvert_explicit)
        _ed_why = {(f, o): w for f, o, w in _ed}
        if reconvert_explicit:
            _log_dry_replaced_exports(_dry_pairs)
        for f, out, _go in _dry_pairs:
            if not _go:
                _lbl = "SKIP (up to date)" if smart_mode else "SKIP (exists)"
                logger.info(f" DRY | {_lbl} | {f.name}")
            elif (f, out) in _ed_why:
                logger.info(f" DRY | would REFUSE | {f.name} | the existing {out.name} "
                            f"{_ed_why[(f, out)]}")
            else:
                _tag = f" [DERIVE: {_dlabel}]" if _dlabel else ""
                logger.info(f" DRY | {f.name} -> {out}{_tag}{_dry_new_export(out)}")
        if _ed:
            logger.warning(f"Dry run: {len(_ed)} existing export(s) no longer match the "
                           f"export this tool wrote (edited or damaged) and would be "
                           f"REFUSED, not overwritten (--overwrite replaces them).")
        logger.info(f"Dry run: {len(pairs) - _n_skip - len(_ed)} files would be converted"
                    + (f"; {_n_skip} would be skipped (output already exists)."
                       if _n_skip else "."))
        _replaced = _dry_run_replaced(o for f, o, _go in _dry_pairs
                                      if _go and (f, o) not in _ed_why)
        # Same bug #267 as cmd_transcode: the ARMED preview only existed in
        # _process_file_group (cmd_auto), so a delete-armed convert dry run
        # never mentioned that sources would be destroyed.
        if DELETE_SOURCE:
            logger.warning(
                f"Dry run: --delete-source is ARMED. Up to {len(pairs) - _n_skip - len(_ed)} "
                f"source file(s) would be DELETED, each only after its output is "
                f"written and passes the integrity check.")
        # Same rule as cmd_transcode: without this the wrapper reads the
        # untouched default and reports the simulation as a real run. The
        # refusals are failures the real run would charge (item 25 — the
        # dry run said errors=0 right below a "REFUSING N"), so they are
        # counted here too.
        if _refused:
            logger.warning(f"Dry run: {len(_refused)} pair(s) would be REFUSED by "
                           f"the provenance check (see above); the real run fails "
                           f"those files.")
        # Round 126 (B1): the list the real run would make before writing.
        _dry_run_list(_dry_pairs, _refused, distance=args.distance,
                      pixel_to_jxl=(direction == "to_jxl"), edited=_ed)
        record_summary(ok=len(pairs) - _n_skip - len(_ed), overwritten=_replaced,
                       skipped=_n_skip,
                       errors=len(_refused) + len(_ed),
                       log_file=log_file, dry_run=True)
        return (0, False)

    # Create the mode-2 output dir only for real runs (dry-run must not write)
    if args.mode == 2 and not args.input.is_file():
        output_root.mkdir(parents=True, exist_ok=True)

    groups = {}
    for f, out in pairs:
        groups.setdefault(out.parent, []).append((f, out))

    logger.info(f"Output groups: {len(groups)}")

    # Safety confirmation for DELETE_SOURCE, in every mode, but only when the
    # plan would even attempt a deletion (see _plan_would_delete_source)
    # Determine if operation is lossy based on direction and settings
    if DELETE_SOURCE and _plan_would_delete_source(pairs, smart_mode, reconvert_explicit):
        if DELETE_CONFIRM:
            if direction == "to_jxl":
                # PNG/JPEG -> JXL: lossy if distance > 0
                is_lossy = args.distance > 0
            else:
                # JXL -> JPEG/PNG: the transcode path (lossless recovery) is a
                # different command; everything on the CONVERT path is a
                # re-encode that can never reproduce the original JXL, so it
                # gets the strict HHMM token — same as cmd_auto's rule.
                is_lossy = True

            if is_lossy:
                if not confirm_deletion_lossy():
                    logger.info("Deletion not confirmed -- exiting.")
                    return (0, True)
            else:
                if not confirm_deletion_jpeg():
                    logger.info("Deletion not confirmed -- exiting.")
                    return (0, True)

    ok = skipped = overwritten = aborted = 0
    err = len(_refused)
    _source_identity.clear()
    _reset_abort()  # a fresh run must not inherit a previous one's latch
    # Which files actually failed, for the wrapper's end-of-run FAILURES list.
    failed_files = [(str(_s), f"refused: output {_o} already exists and {_w}")
                    for _s, _o, _w in _refused]
    _note_refused(_refused)                 # round 127 fix pass 2 (B1)
    # ONE pool for the whole run (see process_group_convert): the per-folder
    # loop this replaces could never fill the pool from a small folder and
    # drained it at every boundary.
    results, moved_finals = process_group_convert(
        pairs, args.workers, direction,
        args.quality, args.distance, args.format, args.bit_depth,
        args.icc_profile, args.ram, args.effort, reconvert_explicit,
        False, smart_mode
    )

    # Handle DELETE_SOURCE for convert mode (lossy), in every mode
    if DELETE_SOURCE:
        _delete_converted_sources(results, pairs, moved_finals)

    # Indexed, never unpacked at a fixed arity: encode_to_jxl's ok-result also
    # carries the source md5 and the JXL self-hash (round 43, #444) — a
    # 4-name unpack crashed every JPEG/PNG -> JXL --force-convert run right
    # after its last file converted, before the summary and the delete gate.
    for result in results:
        src, status, detail = result[0], result[1], result[2]
        if status == "ok":
            ok += 1
        # Counted apart from BOTH skipped and errors: the run gave
        # up before these were tried, so they are neither a policy
        # decision nor a failure.
        elif status == "aborted":
            aborted += 1
        elif status == "reconvert":
            ok += 1
            overwritten += 1
        elif status == "skipped":
            skipped += 1
        elif status == "error":
            err += 1
            failed_files.append((str(src), str(detail)))
        else:
            # A status no branch above counts (a new one, forgotten here) is an
            # error, never silence (refactor plan 261113, A4).
            err += 1
            failed_files.append((str(src), f"internal: status {status!r} is not counted"))

    logger.info(f"\n{'-'*50}")
    logger.info(f"Done: {ok} OK | {overwritten} reconverts | {skipped} skipped | {err} errors")
    if _aborted():
        logger.error(f"RUN ABORTED: {_aborted()}")
        logger.error(f"  {aborted} file(s) were never attempted (not failures).")
    _log_delete_summary()
    logger.info(f"Log: {log_file}")
    record_summary(ok=ok, overwritten=overwritten, skipped=skipped, errors=err,
                   log_file=log_file, failures=failed_files,
                   extras={"Not attempted (run aborted)": aborted, **_delete_extras()})
    return (err, False)


def _delete_converted_sources(results, pairs, moved_finals):
    """The lossy delete gate shared by cmd_convert and the auto mode's convert (_process_file_group), moved here unchanged (refactor plan 261113, A2): the two copies were identical."""
    # Round 127: the original an earlier run sent for a source that now has
    # a perfect output goes BEFORE this gate may delete that source (only
    # while the source is there with the same bytes, _drop_redundant_copies).
    _drop_redundant_copies({r[0] for r in results if r[1] in ("ok", "reconvert")})
    deleted = 0
    src_map = {str(s): (s, out) for s, out in pairs}
    _skip_marks = _lossy_skip_marks(results, src_map)
    for _ri, result in enumerate(results):
        status = result[1]
        # LOSSY direction: nothing can be re-derived, but every lossy
        # output this script writes carries its source's provenance
        # marker — an already-archived source is deleted only when
        # that marker MATCHES (plus the structural check).
        was_skipped = status == "skipped"
        if (status not in ("ok", "reconvert")
                and not (DELETE_SKIPPED and was_skipped)):
            continue
        if _interrupted():
            # #702 (review S2): no source is deleted after a Ctrl+C.
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (interrupted with Ctrl+C) | {Path(result[0]).name}")
            _note_kept_line(result[0], f" KEEP (interrupted with Ctrl+C) | {Path(result[0]).name}")
            continue
        src_path, final_file = src_map.get(result[0], (None, None))
        if src_path is None:
            # Logged and counted like every other refusal of this gate, as
            # process_group_transcode does (#650): a bare continue made the
            # result vanish from the report.
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (final output missing) | {result[0]}")
            _note_kept_line(result[0], f" KEEP (final output missing) | {result[0]}")
            continue
        _src_state = _path_state(src_path)
        if _src_state == _PATH_UNREADABLE:
            # Round 122 (U-31): a source that cannot be looked at is not gone.
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (the source cannot be looked at) | {src_path.name}")
            _note_kept_line(result[0], f" KEEP (the source cannot be looked at) | {src_path.name}")
            continue
        if _src_state == _PATH_ABSENT:
            logger.warning(f" {_SOURCE_GONE} | {src_path.name}")      # #619
            continue
        if _path_state(final_file) != _PATH_PRESENT:
            # Round 122 (U-31): as the transcode gate -- never certify a file
            # that is not there or cannot be looked at.
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (final output missing) | {src_path.name}")
            _note_kept_line(result[0], f" KEEP (final output missing) | {src_path.name}")
            continue
        # Fail closed on a failed staging move: the file at the final
        # path would be a stale pre-existing one, not this run's output.
        if (TEMP2_DIR is not None and not was_skipped
                and os.path.normcase(str(final_file)) not in moved_finals):
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (output never left staging) | {src_path.name}")
            _note_kept_line(result[0], f" KEEP (output never left staging) | {src_path.name}")
            continue
        try:
            _why_keep = (_lossy_decode_keep_reason(src_path, final_file)
                         or _gain_map_keep_reason(src_path, final_file)
                         or _jpeg_trailer_keep_reason(src_path, final_file)
                         or _segments_keep_reason(src_path, final_file)
                         or _png_chunks_keep_reason(src_path, final_file))
            if not _why_keep and _origin_unread_of(src_path):
                # rc8 (Fable's W3): the JXL got no jxlphoto-origin (the hidden
                # generation --on-regeneration counts), and only this file
                # can give it one.
                _why_keep = ("KEEP (its marks could not be read: its JXL carries no "
                             "jxlphoto-origin, which only this file can give it)")
            if not _why_keep:
                # Round 124 (D-5): an output this run wrote that left out what
                # its route cannot carry (the reported verdict).
                _meta_why = _metadata_keep_reason(src_path)
                if _meta_why:
                    _why_keep = f"KEEP (its output leaves metadata out: {_meta_why})"
        except Exception as e:
            # A check that raises keeps its own source and the gate goes on
            # judging the others (review S3: it ended the run in a traceback,
            # the sources after it never judged).
            _why_keep = f"KEEP (the check itself failed: {type(e).__name__}: {e})"
        if _why_keep:
            _delete_stats["kept"] += 1
            logger.warning(f" {_why_keep} | {src_path.name}")
            _note_kept_line(result[0], f" {_why_keep} | {src_path.name}")
            continue
        # THE real recovery gate, ported from the transcode path (process_
        # group_transcode): structural integrity is not enough when the
        # JXL carries a jbrd box. --force-convert --distance 0 on a JPEG
        # yields EXACTLY that (cjxl keeps jbrd at d=0), and a jbrd JXL can
        # pass every structural check while still failing
        # djxl --reconstruct_jpeg — e.g. v2.0.0-v2.0.3 wrote XMP markers
        # into jbrd containers, and exiftool's -tagsfromfile re-serialized
        # the XMP of any source that already had some. The source may only
        # be deleted when the reconstruction ACTUALLY reproduces its
        # bytes. With djxl < 0.12 the test cannot run, and an unverifiable
        # output must block deletion (fail closed).
        # Every JPEG/PNG source, whatever its name says (A-020): a JPEG named
        # .png makes a jbrd archive at d=0 too, and only the reconstruction
        # proves it (a PNG never makes one: its jbrd test can only keep).
        _jb_out = (_jbrd_box_state(final_file)
                   if (final_file is not None and final_file.suffix.lower() == '.jxl'
                       and src_path.suffix.lower() not in JXL_EXTS) else False)
        if _jb_out is None:
            # A-041: cannot tell whether it is a jbrd archive, so neither
            # gate below can be chosen — keep.
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (the output could not be read to tell whether it is "
                           f"a lossless JPEG archive) | {src_path.name}")
            _note_kept_line(result[0], f" KEEP (the output could not be read to tell whether it is "
                           f"a lossless JPEG archive) | {src_path.name}")
            continue
        if _jb_out:
            if _tool_at_least("djxl", 0, 12):
                if not _jxl_reconstructs_to(final_file, src_path):
                    _delete_stats["kept"] += 1
                    logger.warning(
                        f" KEEP (djxl --reconstruct_jpeg does not reproduce "
                        f"this JPEG; run --repair-jbrd to fix markers written "
                        f"by v2.0.0+) | {src_path.name}")
                    _note_kept(result[0], NP_PIXELS, "djxl --reconstruct_jpeg does not "
                               "reproduce this JPEG")               # fix pass 3 (D7)
                    _note_kept_line(result[0], f" KEEP (djxl --reconstruct_jpeg does not reproduce "
                        f"this JPEG; run --repair-jbrd to fix markers written "
                        f"by v2.0.0+) | {src_path.name}")
                    continue
            else:
                _delete_stats["kept"] += 1
                logger.warning(f" KEEP (djxl<0.12: bit-exact recovery cannot be verified) | {src_path.name}")
                _note_kept_line(result[0], f" KEEP (djxl<0.12: bit-exact recovery cannot be verified) | {src_path.name}")
                continue
        if final_file is None or not _verify_file_integrity(final_file):
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (output failed integrity check) | {src_path.name}")
            _note_kept_line(result[0], f" KEEP (output failed integrity check) | {src_path.name}")
            continue
        if not _flush_to_disk(final_file):
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (output could not be flushed to disk) | {src_path.name}")
            _note_kept_line(result[0], f" KEEP (output could not be flushed to disk) | {src_path.name}")
            continue
        if was_skipped and src_path.suffix.lower() in JXL_EXTS:
            # rc8 (Fable's L2): an export of a JXL that was already there is
            # no proof — it may have been retouched since (an editor keeps the
            # marks): a retouched 16-bit PNG deleted its master. A pixel record
            # exists since 2.31.1-dev2 (_export_edited), but an export of an
            # older version has none, and this gate was not widened: only an
            # export this run writes deletes one.
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (the existing {final_file.name} was not written by this "
                           f"run: an export may have been edited since — only an export this "
                           f"run writes deletes its master) | {src_path.name}")
            _note_kept_line(result[0], f" KEEP (the existing {final_file.name} was not written by this "
                           f"run: an export may have been edited since — only an export this "
                           f"run writes deletes its master) | {src_path.name}")
            continue
        if was_skipped and _lossy_skip_unproven(src_path, final_file, _skip_marks):
            _delete_stats["kept"] += 1
            logger.warning(f" {_LOSSY_SKIP_KEEP} | {src_path.name}")
            _note_kept_line(result[0], f" {_LOSSY_SKIP_KEEP} | {src_path.name}")
            continue
        if was_skipped and not _jb_out:
            # Round 124 (D-5): what the existing JXL carries of its JPEG/PNG,
            # checked as it is (never the run's error: this run did not write
            # it); the route by the source's content (A-020). An XMP the
            # writer had to copy by name is told again from the source (N-6
            # of round 124's check): its differences are "left out".
            try:
                if _xmp_would_go_by_name(src_path):
                    _XMP_BY_NAME.add(os.path.normcase(str(final_file)))
                _verdict = _metadata_judge(
                    src_path, final_file,
                    "jpeg->jxl" if _is_jpeg_file(src_path) else "png->jxl",
                    name=final_file.name)
            except Exception as e:
                _verdict = ("unexpected", f"the check itself failed: {type(e).__name__}: {e}")
                _verdict_cls = NP_ENVIRONMENT
            else:
                _verdict_cls = (NP_UNEXPECTED if _verdict and _verdict[0] == "unexpected"
                                else NP_METADATA)
            if _verdict:
                # Round 127 fix pass 3 (C4): the class of the verdict, never
                # read from the words of a reason that quotes the names.
                _note_kept(result[0], _verdict_cls, f"the existing {final_file.name}: metadata "
                           f"{_verdict[0]}: {_verdict[1]}")
                _delete_stats["kept"] += 1
                logger.warning(f" KEEP (the existing {final_file.name}: metadata "
                               f"{_verdict[0]}: {_verdict[1]}) | {src_path.name}")
                _note_kept_line(result[0], f" KEEP (the existing {final_file.name}: metadata "
                               f"{_verdict[0]}: {_verdict[1]}) | {src_path.name}")
                continue
        # Round 114: the pixels, after every cheaper reason above (a decode of
        # each side costs about a second for 24 MP). A JPEG/PNG's pixel JXL is
        # decoded and compared with it (U-07); a 16-bit PNG export is proven
        # against its record and its JXL (U-06). Part of the gate's chain of
        # keep reasons: a check that raises keeps its own source.
        try:
            _why_keep = (_pixel_verdict(src_path, final_file)
                         or _exported_png_keep_reason(src_path, final_file))
        except Exception as e:
            _why_keep = f"KEEP (the check itself failed: {type(e).__name__}: {e})"
        if (_why_keep and not was_skipped
                and _BELOW_THE_FLOOR.format(VERIFY_LOSSY_MIN_PSNR) in _why_keep):
            # A JXL this run wrote that is too far from its source to be its
            # copy: the file's error (exit 1), the source kept, the JXL left
            # where it is for a look (round 124's check N-2). An existing one
            # (--delete-skipped) only keeps its source, as every other reason.
            _delete_stats["kept"] += 1
            _msg = (f"the JXL this run wrote is too far from the picture to replace it "
                    f"({_why_keep[len('KEEP ('):-1]}); the source is kept and the JXL "
                    f"left as it is")
            logger.error(f" {_msg} | {src_path.name}")
            _note_not_perfect(result[0], NP_PIXELS, _msg, output=final_file,
                              action="not converted (error)")       # fix pass 3
            results[_ri] = (result[0], "error", _msg)
            continue
        if _why_keep:
            _delete_stats["kept"] += 1
            logger.warning(f" {_why_keep} | {src_path.name}")
            if _why_keep.startswith((_NOT_THE_PICTURE.split("{")[0],
                                     _CANNOT_COMPARE.split("{")[0])):
                # Fix pass 3 (D3/D5/D6 of the design): the pixel verdict's own
                # constant, never its words.
                _note_kept(result[0], NP_PIXELS, _why_keep[len("KEEP ("):-1])
            _note_kept_line(result[0], f" {_why_keep} | {src_path.name}")
            continue
        if _source_changed_since_read(src_path):
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (source changed since this run read it (edited or re-exported during the run?) — the version on disk now may not be the one archived; the next run judges it) | {src_path.name}")
            _note_kept_line(result[0], f" KEEP (source changed since this run read it (edited or re-exported during the run?) — the version on disk now may not be the one archived; the next run judges it) | {src_path.name}")
            continue
        if _interrupted():
            # Read again right before the delete (#702, review N1).
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (interrupted with Ctrl+C) | {src_path.name}")
            _note_kept_line(result[0], f" KEEP (interrupted with Ctrl+C) | {src_path.name}")
            continue
        try:
            _let_source_go(src_path, [str(final_file)])
            deleted += 1
            _delete_stats["deleted"] += 1
            if was_skipped:
                _delete_stats["deleted_archived"] += 1
            logger.info(f" DELETED source"
                        f"{' (already archived)' if was_skipped else ''}"
                        f" | {src_path.name}")
        except OSError as e:
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP (could not delete source) | {src_path.name}: {e}")
            _note_kept_line(result[0], f" KEEP (could not delete source) | {src_path.name}: {e}")
    if deleted:
        logger.info(f" -> Deleted {deleted} source file(s)")


# --------------------------------------------─
# AUTO MODE (Per-file detection for directories)
# --------------------------------------------─

def _auto_sources(args, announce=True, untouched=None, read=True):
    """The JPEGs, PNGs and JXLs an auto run takes, after --from-jxl,
    --from-jpeg and the one-direction rule of a deleting run (#542): moved
    out of cmd_auto, so _planned_sources asks the same finders (refactor
    C1). announce=False skips the walks whose files the rules below drop
    anyway and only name in a log line: the three lists are the same.
    `untouched` (a list) gets the JXLs the one-direction rule leaves as they
    are: cmd_auto's collision check must still see them (A-005). Mode 3
    leaves out the JXLs in this run's own encode output folders
    (CONVERTED_JXL_FOLDER below the input root) while it encodes too: the
    archives it just wrote are not decoded again (A-050, the owner's P-05)."""
    _common._links_begin(_G, args)
    _from_jxl = getattr(args, "from_jxl", False)
    _from_jpeg = getattr(args, "from_jpeg", False)
    _walk_jpeg = announce or not _from_jxl
    _walk_png = announce or not (_from_jxl or _from_jpeg)
    _walk_jxl = announce or not (DELETE_SOURCE and not (args.decode or _from_jxl))
    if args.mode in (0, 1):
        jpeg_files = find_jpegs_flat(args.input) if _walk_jpeg else []
        png_files = find_pngs_flat(args.input) if _walk_png else []
        jxl_files = find_jxls_flat(args.input, copies=True) if _walk_jxl else []
    else:
        jpeg_files = find_jpegs_recursive(args.input, args) if _walk_jpeg else []
        png_files = find_pngs_recursive(args.input, args) if _walk_png else []
        jxl_files = find_jxls_recursive(args.input, copies=True) if _walk_jxl else []

    # --from-jxl: restrict auto mode to the JXL decode direction. JPEG/PNG
    # inputs are left untouched (used by the wrapper's "JXL -> JPEG auto"
    # workflow, which must never create new JXLs from folder JPEGs).
    if getattr(args, "from_jxl", False):
        if jpeg_files or png_files:
            logger.info(f"--from-jxl: ignoring {len(jpeg_files)} JPEG and {len(png_files)} PNG file(s)")
        jpeg_files = []
        png_files = []

    # --from-jpeg: the mirror image — restrict the encode direction to JPEG
    # sources and leave PNGs untouched. Honoured here too, not just in convert
    # mode: silently ignoring a direction flag would convert (and, under
    # --mode 8, delete) PNGs the user explicitly scoped out.
    elif getattr(args, "from_jpeg", False):
        if png_files:
            logger.info(f"--from-jpeg: ignoring {len(png_files)} PNG file(s)")
        png_files = []

    # #542: a DELETING auto run acts in one direction. Auto mode converts
    # both ways in one folder; armed with --delete-source it decoded a lossy
    # 16-bit master (a TIFF-encoder JXL, no jbrd) into an 8-bit JPEG and
    # deleted the master, and the next run of the same command turned the
    # JXLs it had just archived back into JPEGs. A deleting run decodes JXLs
    # only when that direction was asked for: --from-jxl (what the wrapper's
    # JXL -> JPEG workflow passes) or --decode (which, on a folder, never
    # reaches this function: it is the lossless jbrd recovery).
    if (args.mode == 3 and jxl_files and CONVERTED_JXL_FOLDER
            and not (args.decode or getattr(args, "from_jxl", False))):
        # A-050 (the owner's P-05): mode 3 writes each folder's archives into
        # <folder>/CONVERTED_JXL_FOLDER; the next run decoded every one of
        # them back. Only BELOW the input root: pointing a run AT such a
        # folder still decodes it; --from-jxl / --decode (a decode asked for
        # by hand) are not filtered.
        _own = str(CONVERTED_JXL_FOLDER).strip().lower()
        _kept = []
        for f in jxl_files:
            try:
                _rel = Path(f).relative_to(args.input).parts[:-1]
            except ValueError:
                _rel = ()
            if any(p.lower() == _own for p in _rel):
                continue
            _kept.append(f)
        if len(_kept) != len(jxl_files) and announce:
            logger.info(f"Mode 3: {len(jxl_files) - len(_kept)} JXL file(s) in this run's own "
                        f"'{CONVERTED_JXL_FOLDER}' folders are left as they are (the "
                        f"archives an auto run writes are not decoded back)")
        jxl_files = _kept
    if (DELETE_SOURCE and jxl_files
            and not (args.decode or getattr(args, "from_jxl", False))):
        logger.warning(f"--delete-source: {len(jxl_files)} JXL file(s) left untouched. "
                       f"A deleting run only decodes JXLs when asked to: "
                       f"--from-jxl (every JXL) or --decode (lossless recovery).")
        if untouched is not None:
            untouched.extend(jxl_files)
        jxl_files = []
    jpeg_files, png_files, jxl_files = _without_links(
        args, [jpeg_files, png_files, jxl_files],
        (frozenset() if _from_jxl else JPEG_EXTS)
        | (frozenset() if _from_jxl or _from_jpeg else PNG_EXTS)
        | (JXL_EXTS if args.decode or _from_jxl or not DELETE_SOURCE else frozenset()), copies=True)
    # Round 127: the originals sent earlier (_drop_sent_originals).
    jpeg_files = _drop_sent_originals(
        jpeg_files, lambda f: _planned_output(f, args, lossless=True), read=read,
        single=args.input.is_file())
    png_files = _drop_sent_originals(
        png_files, lambda f: _planned_output(f, args, lossless=False), read=read,
        single=args.input.is_file())
    return jpeg_files, png_files, jxl_files


def cmd_auto(args):
    """Auto-detect per-file for batch processing.

    For directories containing JPEG and/or JXL files:
    - JPEG files         -> lossless transcode encode to JXL
    - JXL files WITH jbrd box -> lossless transcode decode to JPEG
    - JXL files WITHOUT jbrd  -> lossy convert

    Returns (errors, cancelled).
    """
    global _counter, DELETE_SOURCE, STORE_MD5
    _counter = {"done": 0, "total": 0}
    _planned_outputs.clear()        # run-scoped (#615)
    _planned_source_ids.clear()     # run-scoped (A-017)
    _FORCE_REDERIVE.clear()

    if args.icc_profile and not MAGICK_AVAILABLE:
        # Same guard as cmd_convert: without ImageMagick the ICC conversion
        # would be silently skipped and outputs would keep the embedded ICC.
        print("ERROR: --icc-profile/--to-srgb requires ImageMagick (magick) in PATH.")
        sys.exit(1)

    # Handle --no-md5 (was silently ignored on this path)
    if args.no_md5:
        STORE_MD5 = False

    # Handle DELETE_SOURCE from CLI (same as cmd_transcode/cmd_convert)
    if args.delete_source:
        DELETE_SOURCE = True

    log_file = setup_logger()
    _mend_cut_exports(args, not args.decode, args.dry_run)
    if not (args.decode or getattr(args, "from_jxl", False)):   # round 127, m6 a
        _common._log_sending(_G)
    _warn_if_temp_path_long()               # R8b: only a warning
    _apply_staging_args(args)
    # A dry run runs no subprocess (see cmd_convert): the clamp floor is
    # probed only on a real run.
    if not args.dry_run:
        _warn_distance_clamp(args.distance, _min_effective_distance("cjxl"),
                             known=_common._floor_known("cjxl"))

    # A stale staging checksums.md5 from a crashed previous run would leak
    # wrong entries into this run's destination folders — start clean. Skipped
    # on a dry run for the same reason as the sweep: it is a deletion.
    if TEMP2_DIR is not None and not args.dry_run:
        try:
            (Path(TEMP2_DIR) / CHECKSUMS_FILENAME).unlink(missing_ok=True)
        except OSError:
            pass
    
    # Collect JPEG files (encode direction), PNG files (convert encode direction)
    # and JXL files (decode/convert direction). Modes 0 and 1 are flat.
    _untouched_jxls = []
    jpeg_files, png_files, jxl_files = _auto_sources(args, untouched=_untouched_jxls)
    if not args.dry_run and (jpeg_files or png_files):
        _warn_if_version_unknown("cjxl")     # #694: only a run that encodes

    if not jpeg_files and not png_files and not jxl_files:
        logger.warning("No JPEG, PNG or JXL files found.")
        # See cmd_transcode: an empty run still owes the wrapper a summary.
        record_summary(ok=0, overwritten=0, skipped=0, errors=0,
                       log_file=log_file, dry_run=args.dry_run)
        return (0, False)

    if _is_derivative() and (jpeg_files or png_files):
        # Resize/sharpening shape decoded pixels; the encode direction has no
        # such step (cjxl eats the source pixels). Say so rather than ignore.
        logger.warning("--resize-*/--sharpen only apply when decoding JXL: the "
                       "JPEG/PNG -> JXL groups in this run ignore them.")
    if args.icc_profile and (jpeg_files or png_files):
        # Mirror of cmd_convert's to_jxl warning: encode_to_jxl has no
        # colour-conversion step, so --icc-profile/--to-srgb silently did
        # nothing for these groups while decode/lossy groups honor it.
        logger.warning("--icc-profile/--to-srgb is ignored for JPEG/PNG -> JXL encodes "
                       "(no ICC-conversion step on that pipeline).")

    # Separate JXL files by jbrd presence
    jxl_transcode_files = []  # Have jbrd - can decode losslessly to JPEG
    jxl_convert_files = []    # No jbrd - must do lossy convert
    # A-042: a box that could not be read is "cannot tell": the file is an
    # error of this run and joins no group (as the lossy group, its JPEG
    # archive was decoded by its pixels into the recovery's place).
    jxl_unread_files = []

    for f in jxl_files:
        _jb = _jbrd_box_state(f)
        if _jb is None:
            jxl_unread_files.append(f)
        elif _jb:
            jxl_transcode_files.append(f)
        else:
            jxl_convert_files.append(f)
    _unread_failures = []
    for f in jxl_unread_files:
        _why = ("the file could not be read to tell whether it is a lossless JPEG "
                "archive (locked by another program, or gone?): left as it is — run "
                "again")
        logger.error(f"ERROR | {f.name} | {_why}")
        _unread_failures.append((str(f), _why))

    # A-050: a JXL this tool converted from a PNG/JPEG source of THIS run (its
    # jxlphoto-src names that source) is that source's own output, not a JXL
    # to decode: the next run turned each PNG's JXL into a lossy JPEG nobody
    # asked for, and the run after aborted on the duplicate. Read in one batch,
    # only for the JXLs whose stem a source of the run shares. Set aside like
    # an archive next to its JPEG (_archive_pairs_up_to_date); a JXL whose
    # marks cannot be read stays where it was (judged as before).
    _own_outputs = _jxls_made_from_run_sources(jxl_convert_files, jpeg_files + png_files)
    if _own_outputs:
        jxl_convert_files = [f for f in jxl_convert_files
                             if os.path.normcase(str(f)) not in _own_outputs]
        logger.info(f"{len(_own_outputs)} JXL(s) made from a JPEG/PNG of this run (their "
                    f"jxlphoto-src names it): its own output, left as it is — not decoded")
    # A-051: a JPEG archive whose recovered JPEG is already there under
    # another JPEG extension (foto.jpeg, the decode's name foto.jpg): the
    # decode names its output after that file, once proven by content
    # (_archive_of) — never a second copy beside the original.
    _AUTO_OUTPUT_OVERRIDE.clear()
    for f in jxl_transcode_files:
        _o = _planned_output(f, args, lossless=True)
        _sib = _existing_jpeg_twin(_o)
        if _sib is not None and _archive_of(f, _sib):
            _AUTO_OUTPUT_OVERRIDE[os.path.normcase(str(f))] = _sib

    if (_is_derivative() or _COLOUR_DERIVATIVE) and jxl_transcode_files:
        # Resize/sharpening needs PIXELS: the bit-exact reconstruction cannot
        # shape them, so every jbrd file is decoded and re-encoded instead.
        # So does a colour conversion (--to-srgb, --icc-profile; rc7, A3: the
        # archives came back in their own profile, without a word).
        logger.info(f"{len(jxl_transcode_files)} JXL(s) with a JPEG reconstruction are "
                    f"decoded and re-encoded instead (resize/sharpen/colour conversion "
                    f"needs pixels)")
        jxl_convert_files.extend(jxl_transcode_files)
        jxl_transcode_files = []

    total_files = len(jpeg_files) + len(png_files) + len(jxl_transcode_files) + len(jxl_convert_files)
    _counter["total"] = total_files

    # Used by the output-vs-input collision check below (would-write test)
    smart_mode = args.sync
    reconvert_explicit = args.overwrite

    logger.info(f"AUTO MODE | Directory: {args.input}")
    logger.info(f"JPEG files (lossless encode): {len(jpeg_files)}")
    logger.info(f"PNG files (convert encode): {len(png_files)}")
    logger.info(f"JXL with jbrd (lossless decode): {len(jxl_transcode_files)}")
    logger.info(f"JXL without jbrd (lossy): {len(jxl_convert_files)}")
    logger.info(f"Mode: {args.mode} | Workers: {args.workers} | Staging: {TEMP2_DIR or 'disabled'}")
    if not OVERWRITE_GUARD:
        logger.warning("Overwrite guard OFF: an existing output made from another "
                       "source path is overwritten (and logged) instead of refused.")
    if png_files or jxl_convert_files:  # the JPEGs go lossless: not asked
        _common._log_undated(_G)

    # JPEG does not support 16-bit. Switch format to PNG before any group is
    # processed so that staging files and final paths use the correct extension.
    # args.format is None when --format was not passed (default is JPEG), so
    # the check must evaluate the EFFECTIVE format, and "jpg" too.
    if (args.format or "jpeg") in ("jpeg", "jpg") and args.bit_depth == 16:
        logger.warning("JPEG output does not support 16-bit; switching to PNG")
        args.format = "png"

    # Cross-group duplicate detection: the groups below are processed in separate
    # calls, so per-group checks cannot see collisions across them (e.g.
    # photo.jpg + photo.png both -> converted_jxl/photo.jxl). The per-group
    # pair lists are kept so empty groups (everything filtered by mode 6/7)
    # never print a "Processing N" header.
    groups_plan = [
        ("JPEG", jpeg_files, dict(use_transcode=True)),
        ("PNG", png_files, dict(use_transcode=False, direction="to_jxl")),
        ("JXL-jbrd", jxl_transcode_files, dict(use_transcode=True)),
        ("JXL-lossy", jxl_convert_files, dict(use_transcode=False)),
    ]
    planned = {}
    all_pairs = []
    for key, files, kw in groups_plan:
        lst = []
        _process_file_group(files, args, collect_only=lst, **kw)
        planned[key] = lst
        all_pairs.extend(lst)
        # Groups where the mode filter rejected everything never reach the
        # discount in _process_file_group — discount them here so the
        # progress denominator matches reality.
        if not lst and files:
            _counter["total"] = max(0, _counter.get("total", 0) - len(files))
    # An export whose output a source of ANOTHER group shares (a camera JPEG
    # and a PNG export of one name): each group's derivative filter counted
    # only its own duplicates (the second review of rc7, R1). The label is
    # remembered for the run, so the groups' processing leaves it out too.
    if _label_shared_exports(all_pairs, args.mode):
        def _without_exports(lst):
            return [(s, o) for s, o in lst if not _DERIVED_INPUT_LABELS.get(str(s))]
        for _k in planned:
            planned[_k] = _without_exports(planned[_k])
        all_pairs = _without_exports(all_pairs)
    _abort_on_duplicate_outputs(all_pairs)

    # A1 (rc7): a JPEG and its own archive side by side — a resumed --sync run
    # (README, "Smart Sync Mode"). Each is the other's output, so under --sync
    # one direction is always "newer", and the check below aborted the run.
    # When the archive's checksums.md5 line is this JPEG's md5, the pair is up
    # to date: neither file is written (nor rebuilt over its own original).
    # No line, or another md5: the check below judges it as before; so does
    # --overwrite, which asks for every output again.
    # Proven only where it matters: a direction that would write — or a
    # colour conversion/resize, whose copy of the archive would land on its
    # own original JPEG, refused (an error) on every run even when skipped.
    _derive_run = bool(_is_derivative() or _COLOUR_DERIVATIVE)
    _done_pair = [] if args.overwrite else _archive_pairs_up_to_date(
        all_pairs, would_write=lambda s, o: (_derive_run
                                             or should_process(s, o, args.sync, False)))
    # Also an archive alone (--from-jxl: its JPEG is not planned) whose copy
    # would land on the very JPEG it archives: nothing to do there.
    _onto = ([] if (args.overwrite or not _derive_run)
             else _archives_onto_their_jpeg(planned["JXL-lossy"]))
    if _done_pair or _onto:
        _drop = {os.path.normcase(str(p)) for pair in _done_pair for p in pair}
        _drop |= {os.path.normcase(str(p)) for p in _onto}
        # Every list a group is planned from again (the review's S1: a colour
        # conversion or a resize puts the archive in the convert list).
        jpeg_files = [f for f in jpeg_files if os.path.normcase(str(f)) not in _drop]
        png_files = [f for f in png_files if os.path.normcase(str(f)) not in _drop]
        jxl_transcode_files = [f for f in jxl_transcode_files
                               if os.path.normcase(str(f)) not in _drop]
        jxl_convert_files = [f for f in jxl_convert_files
                             if os.path.normcase(str(f)) not in _drop]
        for _k in planned:
            planned[_k] = [(s, o) for s, o in planned[_k]
                           if os.path.normcase(str(s)) not in _drop]
        all_pairs = [(s, o) for s, o in all_pairs if os.path.normcase(str(s)) not in _drop]
        _n_done = len(_drop)
        _counter["total"] = max(0, _counter.get("total", 0) - _n_done)
        if _done_pair:
            logger.info(f"{len(_done_pair)} JPEG(s) next to their own archive (its "
                        f"checksums.md5 line proves it): up to date, neither file is "
                        f"written")
        _onto_only = [p for p in _onto
                      if not any(os.path.normcase(str(p)) == os.path.normcase(str(q))
                                 for pair in _done_pair for q in pair)]
        if _onto_only:
            logger.info(f"{len(_onto_only)} JPEG archive(s) whose copy would land on the "
                        f"very JPEG they archive: left as they are (a copy never "
                        f"replaces the original)")
    else:
        _n_done = 0
    if not args.dry_run:
        _sweep_orphan_temps(dst for _, dst in all_pairs)

    # Output-vs-input collision: e.g. photo.jpg (encode) + photo.jxl (decode) in
    # the same folder. Encoding first would overwrite the decode source before
    # it is ever read — refuse loudly instead of silently losing the original.
    # BUT: if EVERY colliding pair would be skipped anyway (outputs exist and
    # are up to date — i.e. a re-run of a completed batch), it is not a
    # collision at all: log and continue, keeping auto mode idempotent.
    import os as _os
    inputs_norm = set()
    # The unread JXLs too: another source's output must never land on one.
    # And the JXLs a deleting run leaves untouched (#542): an export coming
    # back over its master is the same collision with or without a delete
    # (A-005: the guard used to lose them with the delete).
    for f in (jpeg_files + png_files + jxl_transcode_files + jxl_convert_files
              + jxl_unread_files + _untouched_jxls):
        inputs_norm.add(_os.path.normcase(str(f)))
    collisions = []
    for src, out in all_pairs:
        if _os.path.normcase(str(out)) in inputs_norm and _os.path.normcase(str(out)) != _os.path.normcase(str(src)):
            # Would this pair actually WRITE? (same rule as should_process:
            # smart mode writes only when the source is newer)
            if should_process(src, out, smart_mode, reconvert_explicit):
                collisions.append((src, out))
    if collisions:
        for src, out in collisions[:10]:
            logger.error(f"Output would overwrite another input: {src.name} -> {out.name}")
        if len(collisions) > 10:
            logger.error(f"... and {len(collisions) - 10} more")
        logger.error("Aborting: an output path equals another file that must be processed. "
                     "Rename files or use a different mode/folder.")
        sys.exit(2)

    # Confirm source deletion BEFORE any processing — but AFTER the collision
    # checks above, so a doomed run never asks for the token in vain.
    # Lossy conversion requires stricter confirmation than lossless transcode.
    # Skipped on dry runs (nothing is converted, so nothing would be deleted)
    # and when DELETE_CONFIRM is off. Charged in every mode.
    if (DELETE_SOURCE and not args.dry_run and DELETE_CONFIRM
            and _plan_would_delete_source(
                [_p for _lst in planned.values() for _p in _lst],
                smart_mode, reconvert_explicit)):
        # Lossiness from the PLANNED pairs (post mode-6/7 filter), not the raw
        # lists — otherwise a fully filtered-out group still asks for the token.
        # PNG -> JXL is lossy only at distance > 0 (distance 0 is lossless
        # modular) — cmd_convert's rule; charging the strict HHMM token for a
        # lossless plan trained users to hand it out for nothing. But d=0 is
        # still LOSSLESS, so a PNG-only plan at d=0 must ask the WEAK
        # confirmation (confirm_deletion_jpeg) like cmd_convert does: with
        # both flags below False the folder was emptied with no confirmation
        # at all (2026-09-21 audit, item 6).
        has_lossy = bool(planned["JXL-lossy"]) or (bool(planned["PNG"]) and args.distance > 0)
        has_lossless = (bool(planned["JPEG"]) or bool(planned["JXL-jbrd"])
                        or (bool(planned["PNG"]) and args.distance <= 0))
        if has_lossy:
            if not confirm_deletion_lossy():
                logger.info("Deletion not confirmed -- exiting.")
                return (0, True)
        elif has_lossless:
            if not confirm_deletion_jpeg():
                logger.info("Deletion not confirmed -- exiting.")
                return (0, True)

    # Decode groups run BEFORE encode groups, so a same-stem pair can never
    # have its JXL source overwritten before decoding (extra belt on top of
    # the collision guard above).
    totals = {"ok": 0, "err": len(_unread_failures), "skipped": _n_done, "aborted": 0,
              "overwritten": 0}
    _source_identity.clear()
    _reset_abort()  # once per RUN, not per group: the four _process_file_group
                    # calls below must share one latch, so an abort in the first
                    # stops the rest instead of being forgotten between them.
    # Failure paths ride alongside the counts (kept out of `totals` so the
    # numeric merge below stays a plain sum).
    all_failures = list(_unread_failures)

    def _merge(tally):
        for k in totals:
            totals[k] += tally.get(k, 0)
        all_failures.extend(tally.get("failures", []))

    # Process JXL transcode files (lossless decode to JPEG) — only when the
    # mode filter left something to do (otherwise the header lies).
    if planned["JXL-jbrd"]:
        logger.info(f"\n--- Processing {len(planned['JXL-jbrd'])} JXL files with jbrd (lossless) ---")
        _merge(_process_file_group(jxl_transcode_files, args, use_transcode=True))

    # Process JXL convert files (lossy)
    if planned["JXL-lossy"]:
        logger.info(f"\n--- Processing {len(planned['JXL-lossy'])} JXL files without jbrd (lossy) ---")
        _merge(_process_file_group(jxl_convert_files, args, use_transcode=False))

    # Process JPEG files (lossless encode to JXL)
    if planned["JPEG"]:
        logger.info(f"\n--- Processing {len(planned['JPEG'])} JPEG files (lossless encode) ---")
        _merge(_process_file_group(jpeg_files, args, use_transcode=True))

    # Process PNG files (convert encode to JXL; no lossless transcode for PNG)
    if planned["PNG"]:
        logger.info(f"\n--- Processing {len(planned['PNG'])} PNG files (convert encode) ---")
        _merge(_process_file_group(png_files, args, use_transcode=False, direction="to_jxl"))

    logger.info(f"\n{'-'*50}")
    logger.info(f"AUTO MODE complete | Total: {total_files} files | "
                f"{totals['ok']} OK | {totals['overwritten']} reconverted | "
                f"{totals['skipped']} skipped | {totals['err']} errors")
    if _aborted():
        logger.error(f"RUN ABORTED: {_aborted()}")
        logger.error(f"  {totals['aborted']} file(s) were never attempted (not failures).")
    _log_delete_summary()
    logger.info(f"Log: {log_file}")
    record_summary(
        # A dry run's tallies now model the real run: planned conversions in
        # `ok`, would-be-skips in `skipped` (the per-group tally above), with
        # provenance refusals charged as errors. This used to be
        # `len(all_pairs)` on a dry run — the pre-provenance-filter list — so
        # a refused pair was counted as a conversion (bug #15). `totals["err"]`
        # carries the refusals, so a simulated REFUSING N is never a clean run.
        ok=totals["ok"],
        overwritten=totals["overwritten"], skipped=totals["skipped"],
        errors=totals["err"], log_file=log_file,
        failures=all_failures, dry_run=args.dry_run,
        extras={"Not attempted (run aborted)": totals["aborted"], **_delete_extras()})
    return (totals["err"], False)

def _existing_jpeg_twin(out):
    """The existing file beside `out` (a JPEG output that does not exist)
    with the same stem and another JPEG extension — foto.jpeg for foto.jpg —
    or None (A-051). Sorted, so the answer does not depend on the folder's
    order."""
    if out is None or Path(out).suffix.lower() not in JPEG_EXTS:
        return None
    out = Path(out)
    if _path_state(out) != _PATH_ABSENT:
        return None
    for ext in sorted(JPEG_EXTS):
        if ext == out.suffix.lower():
            continue
        twin = out.with_suffix(ext)
        try:
            if twin.is_file():
                return twin
        except OSError:
            continue
    return None


def _jxls_made_from_run_sources(jxls, sources) -> set:
    """normcase(jxl) for every JXL of `jxls` whose jxlphoto-src names one of
    `sources` (the JPEGs/PNGs of this auto run): that source's own output
    (A-050). One batched read, only of the JXLs whose stem a source shares;
    a JXL whose marks cannot be read is not in the answer."""
    stems = {os.path.normcase(Path(s).stem) for s in sources}
    cands = [Path(j) for j in jxls if os.path.normcase(Path(j).stem) in stems]
    if not cands:
        return set()
    ids = {_source_path_id(s) for s in sources
           if os.path.normcase(Path(s).stem) in {os.path.normcase(c.stem) for c in cands}}
    marks = _read_source_markers_batch(cands)
    found = set()
    for j in cands:
        info = marks.get(str(j)) or {}
        if not info.get("unread") and info.get("src") in ids:
            found.add(os.path.normcase(str(j)))
    return found


def _archive_pairs_up_to_date(pairs, would_write=None) -> list:
    """(jpeg, jxl) for every JPEG of an auto run whose output is a JXL whose
    own output is that same JPEG, when the JXL is a lossless archive (a jbrd
    box) whose checksums.md5 line is the JPEG's md5: an archive next to its
    own original, up to date both ways (A1, rc7). No line, a line that cannot
    be read, another md5, a JXL without a jbrd box (a lossy JXL under a stale
    line) or a JPEG that cannot be read: not proven, left to the collision
    check. `would_write(src, out)`: only a pair one of whose two directions
    would write is proven (the only kind the collision check flags) — a plain
    run reads no JPEG for it (the review's S6). The pair is matched by stem
    across the JPEG extensions (A-051: foto.jpeg's archive decodes to the name
    foto.jpg), proven by content like any other (_archive_of)."""
    by_src = {os.path.normcase(str(s)): (Path(s), Path(o)) for s, o in pairs}
    found = []
    for s, o in pairs:
        s, o = Path(s), Path(o)
        if s.suffix.lower() not in JPEG_EXTS or o.suffix.lower() not in JXL_EXTS:
            continue
        back = by_src.get(os.path.normcase(str(o)))
        if back is None:
            continue
        _b = back[1]
        if os.path.normcase(str(_b)) != os.path.normcase(str(s)) and not (
                _b.suffix.lower() in JPEG_EXTS
                and os.path.normcase(str(_b.with_suffix(""))) == os.path.normcase(
                    str(s.with_suffix("")))):
            continue
        if would_write is not None and not (would_write(s, o) or would_write(o, _b)):
            continue
        if _archive_of(o, s):
            found.append((s, o))
    return found


def _archive_of(jxl: Path, jpeg: Path) -> bool:
    """Is `jxl` the lossless archive of `jpeg`? A jbrd box, a checksums.md5
    line that is the JPEG's md5, and the JXL bound to that line by its content
    (its self-hash line, else a reconstruction: _jxl_binds_to_archived_jpeg —
    a JXL replaced under the same name keeps the old line; the second review
    of rc7). Anything that cannot be read: False."""
    if _jbrd_box_state(jxl) is not True:      # None (cannot read): not proven
        return False
    stored = read_md5_db(jxl)
    if not stored:
        return False
    try:
        if md5_of_file(jpeg) != stored:
            return False
    except OSError:
        return False
    return _jxl_binds_to_archived_jpeg(jxl, jpeg, stored)


def _archives_onto_their_jpeg(pairs) -> list:
    """The JXL sources among `pairs` (the convert group of a colour conversion
    or a resize) whose copy would land on the very JPEG they archive (an
    existing JPEG, _archive_of): the copy cannot replace the original, so
    there is nothing to do — the derivative check refused each on every run
    (`--from-jxl --to-srgb` in place: the second review of rc7)."""
    found = []
    for s, o in pairs:
        s, o = Path(s), Path(o)
        if s.suffix.lower() not in JXL_EXTS or o.suffix.lower() not in JPEG_EXTS:
            continue
        # By stem across the JPEG extensions too (A-051): foto.jpeg is the
        # JPEG the copy named foto.jpg would stand beside.
        target = o if _path_state(o) != _PATH_ABSENT else _existing_jpeg_twin(o)
        if target is not None and _archive_of(s, target):
            found.append(s)
    return found


def _label_shared_exports(pairs, mode) -> bool:
    """Read the jxlphoto-derived mark of every JPEG/PNG source whose output
    another source of the run shares, into the run's labels
    (_DERIVED_INPUT_LABELS), modes 6/7 as _drop_derivative_pairs. Auto mode
    plans its JPEGs and PNGs apart, so each group's _drop_derivative_pairs saw
    only its own duplicates: a camera JPEG and a PNG export of one name, run 2
    and after aborted on the duplicate (the second review of rc7, R1). True
    when an export was found."""
    if not (mode == 6 or (mode == 7 and not EXPORT_JPEG_SUBFOLDER)):
        return False
    shared = {}
    for _s, o in pairs:
        k = os.path.normcase(str(o))
        shared[k] = shared.get(k, 0) + 1
    needle = DERIVED_XMP_PREFIX.encode("ascii")
    found = False
    for s, o in pairs:
        s = Path(s)
        if ((s.suffix.lower() in JPEG_EXTS or s.suffix.lower() in PNG_EXTS)
                and str(s) not in _DERIVED_INPUT_LABELS
                and shared[os.path.normcase(str(o))] > 1):
            label = DERIVED_XMP_PREFIX if _image_xmp_mentions(s, needle) else None
            _DERIVED_INPUT_LABELS[str(s)] = label
            found = found or bool(label)
    return found


def _process_file_group(files, args, use_transcode=True, direction="from_jxl", collect_only=None):
    """Process a group of files with the same method.
    use_transcode=True: lossless JPEG<->JXL (direction per extension).
    use_transcode=False: convert; direction='from_jxl' (decode to image) or
    'to_jxl' (encode image to JXL, e.g. PNG inputs in auto mode).
    collect_only: when a list is given, only build output pairs into it and
    return (pre-pass for cross-group duplicate detection)."""
    # Each output's path: _planned_output (lossless JPEG<->JXL, direction per
    # extension, or the convert route; mode 2 convert reads the RAW
    # args.output there, so the suffix-folder branch of resolve_output_convert
    # can fire, as in cmd_convert).

    # Build output pairs
    pairs = []
    default_depth = 8  # safe default; refined below for lossy convert output
    if not use_transcode and direction != "to_jxl":
        # Lossy convert: output format defaults to JPEG if not specified.
        fmt_eff = args.format or "jpeg"
        # Default bit depth per format, matching cmd_convert behavior
        default_depth = 8 if fmt_eff in ("jpeg", "jpg") else PNG_DEFAULT_BIT_DEPTH
        bit_depth_eff = args.bit_depth or default_depth
        # JPEG does not support 16-bit: the output is a PNG (_convert_ext)
        # so staging files and final paths agree (same fix as cmd_convert
        # #124). Otherwise decode_to_image switches extension at runtime and
        # the staged file is orphaned (never promoted to the destination).
        if fmt_eff in ("jpeg", "jpg") and bit_depth_eff == 16:
            if collect_only is None:
                logger.warning("JPEG output does not support 16-bit; switching to PNG")
    for f in files:
        out = _planned_output(f, args, lossless=use_transcode)
        if out and use_transcode:
            # A-051: the recovered JPEG already there as foto.jpeg (cmd_auto).
            out = _AUTO_OUTPUT_OVERRIDE.get(os.path.normcase(str(f)), out)
        if out:
            pairs.append((f, out))

    # A JPEG/PNG export (jxlphoto-derived) is not archived either (rc7, A4).
    if not args.input.is_file():
        pairs = _drop_derivative_pairs(pairs, args.mode,
                                       overwrite=bool(getattr(args, "overwrite", False)))

    if collect_only is not None:
        # Pre-pass: only collect pairs for cross-group duplicate detection
        collect_only.extend(pairs)
        return {"ok": 0, "err": 0, "skipped": 0}

    # A resized, sharpened or colour-converted copy is made of the photo, not
    # of a split TIFF's thumbnail page (#555); the discount below counts them.
    if (not use_transcode and direction == "from_jxl"
            and (_is_derivative() or args.icc_profile)):
        pairs = _skip_thumbnail_pages(pairs, dry_run=args.dry_run)

    # Discount files filtered out by modes 6/7 from the progress total
    _counter["total"] = max(0, _counter.get("total", 0) - (len(files) - len(pairs)))

    _abort_on_duplicate_outputs(pairs)
    if not args.dry_run:
        _sweep_orphan_temps(dst for _, dst in pairs)
        _record_planned_outputs(pairs)
        _record_source_ids_at_planning(pairs)
    _others = len(_OTHER_PHOTOS)
    pairs, _refused = _provenance_filter(
        pairs, args.mode,
        decode_lossless=(use_transcode and all(
            s.suffix.lower() == '.jxl' for s, _o in pairs)),
        output_arg=args.output, source_root=_prov_src_root(args),
        would_write=lambda s, o: should_process(s, o, args.sync, args.overwrite),
        dry_run=args.dry_run, explicit_overwrite=args.overwrite,
        lossless_route=use_transcode, workers=args.workers)
    # A-057: only the decode group derives (an encode ignores the resize).
    if direction == "from_jxl" and (_is_derivative()
                                    or (not use_transcode and _COLOUR_DERIVATIVE)):
        # A resized, sharpened or colour-converted output is a derivative
        # (#691): never overwrite a file that is not one of ours, re-derive
        # when the recipe changed.
        pairs, _der_refused = _check_derivative_targets(
            pairs, args.icc_profile, dry_run=args.dry_run)
        if _der_refused:
            _refused = _refused + _der_refused
    _others = len(_OTHER_PHOTOS) - _others
    if _refused or _others:
        _counter["total"] = max(0, _counter.get("total", 0) - len(_refused) - _others)
    # A refusal is a FAILURE, not a quiet skip: the file was not converted and
    # needs a human, so it must reach the exit code and the wrapper's recap —
    # exactly as cmd_transcode and cmd_convert already do. cmd_auto only ever
    # subtracted the refusals from the progress total, so an auto run that
    # refused EVERY file exited 0 with an empty failure list: a scheduled job
    # saw a clean run and only the log said otherwise.
    _note_refused(_refused)                 # round 127 fix pass 2 (B1)
    _refused_tally = {
        "ok": 0, "err": len(_refused), "skipped": 0, "aborted": 0, "overwritten": 0,
        "failures": [(str(_s), f"refused: output {_o} already exists and {_w}")
                     for _s, _o, _w in _refused],
    }

    if args.dry_run:
        # An existing output means the real run reports SKIP, not a conversion
        # (should_process — the same predicate the workers use), and the
        # provenance REFUSALS were already dropped from `pairs`. The tally
        # therefore carries the real plan, not `len(all_pairs)` (which counted
        # refused pairs as conversions — bug #15). cmd_transcode and
        # cmd_convert report their dry runs the same way.
        _dry_pairs = [(f, out, (os.path.normcase(str(out)) in _FORCE_REDERIVE
                                or should_process(f, out, args.sync, args.overwrite)))
                      for f, out in pairs]
        _same = (_dry_same_jpegs(_dry_pairs, args.workers, not args.no_verify)
                 if use_transcode and direction == "from_jxl" else set())
        _dry_pairs = [(f, out, _go and out not in _same) for f, out, _go in _dry_pairs]
        _n_skip = sum(1 for _f, _o, _go in _dry_pairs if not _go)
        _dlabel = (_current_derived_label(args.icc_profile)
                   if direction == "from_jxl" and (_is_derivative()
                                                   or (not use_transcode and _COLOUR_DERIVATIVE))
                   else None)
        # L2: an existing export edited since this tool wrote it is refused
        # by the real run (unless --overwrite).
        _ed = _dry_edited_exports(_dry_pairs, args.overwrite)
        _ed_why = {(f, o): w for f, o, w in _ed}
        if args.overwrite:
            _log_dry_replaced_exports(_dry_pairs)
        for f, out, _go in _dry_pairs:
            if not _go:
                _lbl = ("SKIP (up to date: the same JPEG is there, byte for byte)" if out in _same
                        else "SKIP (up to date)" if args.sync else "SKIP (exists)")
                logger.info(f" DRY | {_lbl} | {f.name}")
            elif (f, out) in _ed_why:
                logger.info(f" DRY | would REFUSE | {f.name} | the existing {out.name} "
                            f"{_ed_why[(f, out)]}")
            else:
                _tag = f" [DERIVE: {_dlabel}]" if _dlabel else ""
                logger.info(f" DRY | {f.name} -> {out}{_tag}{_dry_new_export(out)}")
        if _ed:
            logger.warning(f"Dry run: {len(_ed)} existing export(s) no longer match the "
                           f"export this tool wrote (edited or damaged) and would be "
                           f"REFUSED, not overwritten (--overwrite replaces them).")
        logger.info(f"Dry run: {len(pairs) - _n_skip - len(_ed)} file(s) would be processed"
                    + (f"; {_n_skip} would be skipped (output already exists)."
                       if _n_skip else "."))
        if DELETE_SOURCE:
            logger.warning(
                f"Dry run: --delete-source is ARMED. Up to "
                f"{len(pairs) - _n_skip + len(_same) - len(_ed)} source file(s) in this group "
                f"would be DELETED.")
        # Zeros for the CONVERSION were wrong (a dry run's topline must model
        # the real run), but the provenance REFUSALS are separate: the real run
        # charges them as errors, so the simulation reports the same tally
        # instead of errors=0 right below a "REFUSING N" (item 25).
        # _provenance_filter has already logged each refusal, so they are
        # not invisible.
        _dry_tally = dict(_refused_tally)
        _dry_tally["ok"] = len(pairs) - _n_skip - len(_ed)
        _dry_tally["skipped"] = _n_skip
        _dry_tally["overwritten"] = _dry_run_replaced(
            o for f, o, _go in _dry_pairs if _go and (f, o) not in _ed_why)
        _dry_tally["err"] = _refused_tally["err"] + len(_ed)
        _dry_tally["failures"] = (list(_refused_tally["failures"])
                                  + [(str(f), f"refused: the existing {o.name} {w}")
                                     for f, o, w in _ed])
        # Round 126 (B1): the list the real run would make before writing
        # (its failures are the tally's own, above).
        _dry_run_list(_dry_pairs, _refused, distance=getattr(args, "distance", None),
                      pixel_to_jxl=(not use_transcode and direction == "to_jxl"))
        return _dry_tally

    if not pairs:
        # Everything in this group was refused. Returning zeros here was the
        # other half of the same bug.
        return _refused_tally

    # The transcode resolver takes no rename parameters (item 24): in auto
    # mode the convert groups DO apply --rename-from/--rename-to, so the
    # warning is scoped to the groups that ignore them — not shouted for the
    # whole run.
    if use_transcode and (getattr(args, "rename_from", "")
                          or getattr(args, "rename_to", "")):
        logger.warning("--rename-from/--rename-to are ignored for the JPEG->JXL "
                       "transcode paths in this group (only the lossy convert "
                       "path applies them)")

    tally = dict(_refused_tally)
    tally["failures"] = list(_refused_tally["failures"])

    def _accumulate(results):
        for r in results:
            st = r[1]
            if st in ("ok", "reconvert", "overwrite"):
                tally["ok"] += 1
                # Counted as well as folded into ok, exactly like cmd_transcode
                # and cmd_convert do. Without this cmd_auto reported
                # overwritten=0 on every run, so the wrapper's manifest recap
                # showed "ovw 0" for a pass that reconverted the whole folder.
                if st in ("reconvert", "overwrite"):
                    tally["overwritten"] += 1
            elif st == "skipped":
                tally["skipped"] += 1
            elif st == "aborted":
                # Named explicitly: the catch-all below calls everything else
                # an error, which would turn every never-attempted file into a
                # reported failure — the exact wall of noise the abort removes.
                tally["aborted"] += 1
            else:
                tally["err"] += 1
                # r[0] is the source path; r[2] is the reason (or the output
                # path for md5_fail, which has no message of its own).
                reason = "MD5 verification failed" if st == "md5_fail" else str(r[2])
                tally["failures"].append((str(r[0]), reason))

    # ONE pool per direction for the whole group, not one per output FOLDER:
    # auto mode runs on mixed libraries where modes 3/5/6/7 create a folder per
    # shoot, and the old per-folder loop could never fill the pool from any of
    # them. process_group_* still flushes staging per folder.
    if use_transcode:
        # Separate JPEG encode vs JXL decode: they call different workers.
        encode_pairs = [(s, f) for s, f in pairs if s.suffix.lower() in ('.jpg', '.jpeg', '.jfif', '.jpe')]
        decode_pairs = [(s, f) for s, f in pairs if s.suffix.lower() == '.jxl']
        if encode_pairs:
            _accumulate(process_group_transcode(
                encode_pairs, args.workers, decode=False,
                verify=not args.no_verify, mode=args.mode,
                reconvert_val=args.overwrite, smart=args.sync, effort=args.effort
            ))
        if decode_pairs:
            _accumulate(process_group_transcode(
                decode_pairs, args.workers, decode=True,
                verify=not args.no_verify, mode=args.mode,
                reconvert_val=args.overwrite, smart=args.sync, effort=args.effort
            ))
    else:
        results, moved_finals = process_group_convert(
            pairs, args.workers, direction=direction,
            quality=args.quality, distance=args.distance,
            fmt=args.format or "jpeg",
            bit_depth=args.bit_depth or (default_depth if direction == "from_jxl" else 8),
            output_icc=args.icc_profile, use_ram=args.ram,
            effort=args.effort, reconvert_val=args.overwrite,
            use_internal_srgb=False, smart=args.sync
        )
        # Handle DELETE_SOURCE for lossy convert (auto mode), in every mode;
        # counted after the gate, which can turn a file into an error (N-2).
        if DELETE_SOURCE:
            _delete_converted_sources(results, pairs, moved_finals)
        _accumulate(results)

    return tally

# --------------------------------------------─
# AUTO MODE (Per-file detection for directories)
# --------------------------------------------─
# MAIN ENTRY POINT (Auto-routing)
# --------------------------------------------─

def build_parser():
    """The CLI parser, split out of main() so tests can build an args namespace
    without going through sys.argv (and without duplicating 90 add_argument
    calls that would then drift)."""
    parser = argparse.ArgumentParser(
        description="JPEG XL Toolkit - Auto-routing edition",
        allow_abbrev=False,     # a shortened flag is an error (v2.30.0)
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Auto-detection (no subcommand needed for single files):
  photo.jpg       -> transcode encode (lossless to JXL)
  photo.jxl       -> transcode decode if jbrd present, else convert
  photo.png       -> convert to JXL

Explicit flags (for directories or override):
  %(prog)s <input> --force-transcode [options]   # lossless JPEG<->JXL
  %(prog)s <input> --force-convert  [options]     # lossy with ICC support

Examples:
  %(prog)s photo.jpg --mode 1                      # auto: transcode to converted_jxl/
  %(prog)s photo.jxl --format png                  # auto: to PNG (the master's depth)
  %(prog)s ./folder --force-transcode --mode 8     # explicit: batch transcoding
  %(prog)s photo.jxl --force-convert --format jpeg --quality 95
        """
    )

    parser.add_argument("--version", action="version",
                        version=f"{TOOLKIT_NAME} {TOOLKIT_VERSION}")

    # Global options
    parser.add_argument("input", type=Path, help="Input file or folder")
    # choices, like the encoder and decoder: without it --mode 9 sailed through
    # argparse and died deep inside resolve_output_transcode with a raw
    # ValueError traceback, after the log header and "Files found: N" had
    # already been printed. default stays None — main() picks the per-command
    # default (TRANSCODE_DEFAULT_MODE / CONVERT_DEFAULT_MODE) from it.
    parser.add_argument("--mode", type=int, default=None, choices=range(9),
                        help="Output mode 0-8 (0=in-place, 1=subfolder, etc)")
    parser.add_argument("--workers", type=int, default=min(os.cpu_count() or 4, 16),
                        help="Parallel workers")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing files")
    parser.add_argument("--sync", action="store_true",
                        help="Smart mode: only process if source is newer than destination")
    parser.add_argument("--clean-staging", action="store_true",
                        help="Before converting, delete staging leftovers from EARLIER "
                             "runs (failed outputs kept for inspection). Files touched in "
                             "the last hour are left alone: a concurrent run may own them")
    parser.add_argument("--staging", type=str, default=None, help="Staging directory")

    # Format options (for convert/from_jxl)
    parser.add_argument("--format", type=str, choices=["jpeg", "jpg", "png"], default=None,
                        help="Output format (for a JXL decode; default jpeg). A PNG takes "
                             "the master's depth unless --bit-depth says otherwise.")
    parser.add_argument("--quality", type=int, default=JPEG_DEFAULT_QUALITY,
                        help="JPEG quality 1-100")
    parser.add_argument("--distance", type=float, default=1.0,
                        help="JXL butteraugli distance for lossy encoding (0.0=lossless, 1.0=default, higher=smaller)")
    parser.add_argument("--bit-depth", type=int, choices=[8, 16], default=None,
                        help="Output bit depth (PNG only). Default: the master's depth — "
                             "8 bits for an 8-bit master, PNG_DEFAULT_BIT_DEPTH "
                             f"({PNG_DEFAULT_BIT_DEPTH}) for the others")
    parser.add_argument("--icc-profile", type=str, default=None,
                        help="ICC profile for color conversion (requires ImageMagick). "
                             "A file path, or a built-in name: sRGB, AdobeRGB "
                             "(Adobe RGB (1998)-compatible)")
    parser.add_argument("--to-srgb", action="store_true",
                        help="Shortcut for --icc-profile sRGB")

    # Output shaping (JXL -> JPEG/PNG only; ignored with a warning when encoding)
    _resize_group = parser.add_mutually_exclusive_group()
    _resize_group.add_argument("--resize-long", type=int, default=None, metavar="PX",
                               help="Output long edge in pixels (aspect kept; never "
                                    "upscales without --allow-upscale)")
    _resize_group.add_argument("--resize-short", type=int, default=None, metavar="PX",
                               help="Output short edge in pixels")
    _resize_group.add_argument("--resize-percent", type=float, default=None, metavar="P",
                               help="Output size as a percentage of the source")
    parser.add_argument("--allow-upscale", action="store_true",
                        help="Let --resize-* enlarge an image smaller than the target")
    parser.add_argument("--sharpen", choices=["none", "screen", "print"], default="none",
                        help="Output sharpening after the resize (Lab L channel only)")
    parser.add_argument("--sharpen-sigma", type=float, default=None,
                        help="Override the preset sigma (px)")
    parser.add_argument("--sharpen-gain", type=float, default=None,
                        help="Override the preset gain (1.0 = 100%%)")
    parser.add_argument("--sharpen-threshold", type=float, default=None,
                        help="Override the preset threshold (0-1)")

    # Transcode specific
    parser.add_argument("--decode", action="store_true", help="Force decode direction")
    parser.add_argument("--no-md5", action="store_true", help="Skip MD5 storage")
    parser.add_argument("--no-verify", action="store_true", help="Skip MD5 verify on decode")
    parser.add_argument("--delete-source", action="store_true",
                        help="Delete source after a verified conversion, in ANY mode. "
                             "IRREVERSIBLE")
    parser.add_argument("--provenance", type=str, default=None,
                        choices=["path", "content"],
                        help="How an EXISTING output is matched to the source about "
                             "to overwrite it. Every --sync/--overwrite run refuses to "
                             "overwrite an output that is provably another source's "
                             "(marker; for lossless JPEG archives checksums.md5, or "
                             "djxl --reconstruct_jpeg when there is no line); "
                             "with --delete-source in modes 2/4/5/6/7 every existing "
                             "output must also prove it came from this source. "
                             "path (default, free) compares the recorded LOCATION; "
                             "content also accepts matching source bytes, so it "
                             "survives MOVED folders. The lossless JXL->JPEG path "
                             "uses checksums.md5 instead, since its output must stay "
                             "byte-identical and cannot carry a marker.")
    parser.add_argument("--no-overwrite-guard", action="store_true",
                        help="Allow overwriting an existing output whose provenance "
                             "marker names a DIFFERENT source (a renamed or moved "
                             "folder, or another photo with the same name). Each such "
                             "overwrite is logged. For libraries whose sources are "
                             "never deleted; refused together with --delete-source. "
                             "Same as OVERWRITE_GUARD = False.")
    parser.add_argument("--new-export", choices=["refuse", "replace"], default=None,
                        help="JPEG -> JXL without loss: a JPEG that was exported again, where "
                             "its JXL is the exact archive of the export before it. refuse "
                             "(default): that JXL stays and the run ends with exit code 1. "
                             "replace: when both name the same capture time, have the same size "
                             "in pixels and show the same scene, the old JXL is moved whole into "
                             "the folder "
                             f"'{_common.ASIDE_FOLDER}' on the same drive and the new one "
                             "takes its place; anything not sure is refused as before. Never "
                             "with --delete-source. Same as NEW_EXPORT.")
    parser.add_argument("--new-export-yes", metavar="N", type=int, default=None,
                        help="Beside --new-export replace, typed by hand: ten or more JXLs, and "
                             "over half of a run's, are never replaced at once by new exports "
                             "(a program that writes into every JPEG would do that each night). "
                             "They stay and the run names their number; N, that number, says yes "
                             "to as many. Never keep it in a scheduled command.")
    parser.add_argument("--undated-other-scene", choices=["refuse", "replace"], default=None,
                        help="Only in a run that deletes its sources, or where an "
                             "original was set aside since, and only "
                             "where no camera wrote the capture time of both the file and "
                             "the output it would write over (scans: no time, or one given "
                             "to the roll). When it is not proven that the two hold the same photo "
                             "(the same bytes, the same picture, or one made from the other), "
                             "refuse (default) keeps both files and the run ends with exit "
                             "code 1; replace writes over the older one and names it in the "
                             "log. Two different capture times are never replaced so. "
                             "Same as UNDATED_OTHER_SCENE.")
    parser.add_argument("--delete-skipped", action="store_true",
                        help="[with --delete-source] Also delete sources whose output "
                             "ALREADY EXISTS (reported as SKIP), so an archive interrupted "
                             "between the conversion and the unlink can be finished. "
                             "Lossless JPEG<->JXL: provenance is PROVEN against "
                             "checksums.md5. LOSSY directions: the existing output must "
                             "carry the provenance marker of THIS source (every lossy "
                             "output this script writes has one) and pass the "
                             "structural check")
    parser.add_argument("--delete-confirm-off", action="store_true",
                        help="Skip the interactive delete confirmation. For automation/"
                             "wrappers that already asked the user.")
    parser.add_argument("--export-subfolder", type=str, default=None,
                        help="[Mode 7] Only process files inside this subfolder of the "
                             "export marker (default: empty = all subfolders).")
    parser.add_argument("--from-jxl", action="store_true",
                        help="[Auto mode] Restrict processing to .jxl files only "
                             "(JPEG/PNG files in the folder are left untouched).")
    parser.add_argument("--from-jpeg", action="store_true",
                        help="[Convert/Auto mode] Restrict JPEG->JXL conversion to JPEG "
                             "files only (PNGs in the folder are left untouched).")
    parser.add_argument("--effort", type=int, default=CJXL_EFFORT, choices=range(1, 11),
                        help="cjxl effort 1-10")

    # Convert specific
    parser.add_argument("--ram", action="store_true", default=True, help="Accepted for CLI compatibility; no effect. The transcoder picks the route itself: colour-converted and resized copies decode in memory where they can (since v2.30.2), otherwise through a temporary PNG")
    parser.add_argument("--no-ram", dest="ram", action="store_false", help="Accepted for CLI compatibility; no effect (see --ram)")
    parser.add_argument("--links", metavar="FILE", default=None, help=_common.LINKS_HELP)
    parser.add_argument("--link", nargs=3, action=_common._LinkAnswer, default=None,
                        metavar=("leave", "LINK", "PLACE"), help=_common.LINK_HELP)
    parser.add_argument("--dry-run", action="store_true", help="Show what would happen")
    parser.add_argument("--summary-json", action="store_true",
                        help="Print one machine-readable line at the end, ##JXLSUM## {...}, "
                             "for a program to read (the wizard's folder list reads it)")
    # For a program (jxl-photo's window), not for a person: AGENTS.md says why
    # the help does not name it. Its brothers, --set-aside LIST, --set-aside-back
    # FOLDER and --set-aside-delete FOLDER, never reach the parser
    # (_common._aside_command).
    parser.add_argument("--set-aside-look", metavar="OUT", help=argparse.SUPPRESS)
    # The wizard's word about the other folders of the same list (_too_many_at_once).
    parser.add_argument("--new-export-step", metavar="N:OF", help=argparse.SUPPRESS)
    parser.add_argument("--serve", action="store_true",
                        help="Serve mode, for a program that converts many files one at "
                             "a time (photo-backup): read one job per line on stdin (JSON: "
                             "id, input, output), run each like a single call with the "
                             "other options of this command line, answer one JSON line per "
                             "job on stdout. Never deletes. See the README.")
    _shown_conv = repr(CONVERT_OUTPUT_FOLDER).replace("%", "%%")
    parser.add_argument("--output-name", type=str, default=None,
                        help="[Convert path, modes 1 and 3] The output subfolder's name "
                             f"(default: CONVERT_OUTPUT_FOLDER, {_shown_conv}). Empty = "
                             f"{str(CONVERTED_JXL_FOLDER).replace('%', '%%')} or "
                             f"{str(RECOVERED_JPEG_FOLDER).replace('%', '%%')}, "
                             "the transcode path's folders")
    parser.add_argument("output", nargs="?", type=Path, default=None,
                        help="Output directory (mode 0 single file)")
    parser.add_argument("--output-suffix", type=str, default=None,
                        help="[Convert mode 2] Opt-in: put outputs in <folder><suffix>/ "
                             "sibling folders instead of flat into the input root "
                             "(default: flat, matching the transcode path)")
    parser.add_argument("--rename-from", type=str, default="", help="Rename pattern")
    parser.add_argument("--rename-to", type=str, default="", help="Rename replacement")

    parser.add_argument("--keep-folders", action="store_true",
                        help=_common.KEEP_FOLDERS_HELP)

    # Export marker (must match wrapper's configured marker)
    parser.add_argument("--export-marker", type=str, default=None,
                        help="Folder name marker for modes 6/7 (default: script setting EXPORT_MARKER)")
    # The setting's value is shown: argparse formats a help with `%`, so a
    # folder named "100%off" must reach it as "100%%off" (#661).
    parser.add_argument("--export-jpeg-folder", type=str, default=None,
                        help="[Modes 6/7, JXL -> JPEG/PNG] Output folder created under "
                             "the export marker (default: script setting "
                             f"EXPORT_JPEG_FOLDER, '{EXPORT_JPEG_FOLDER.replace('%', '%%')}'). "
                             "Overrides EXPORT_JPEG_FOLDER.")

    # Force override
    parser.add_argument("--force-transcode", action="store_true",
                        help="Force transcode command")
    parser.add_argument("--force-convert", action="store_true",
                        help="Force convert command")

    # Repair
    parser.add_argument("--repair-jbrd", action="store_true",
                        help="AUDIT/REPAIR mode (no conversion): scan every JXL "
                             "under the input for broken JPEG reconstruction "
                             "(v2.0.0-v2.0.3 wrote XMP markers into jbrd "
                             "containers, which makes djxl --reconstruct_jpeg "
                             "fail for sources that already had XMP). Files "
                             "whose reconstruction fails are fixed by "
                             "stripping those markers and retested. --dry-run "
                             "reports without writing. Exit 1 if any file is "
                             "still broken.")
    parser.add_argument("--answer", metavar="OUT", default=None,
                        help="[--repair-jbrd --dry-run only] also write what is known of "
                             "each file to OUT (.jsonl), one JSON line per file, as "
                             "the audit goes: path, size, date, state, reason. A file "
                             "whose JPEG does not come back is asked a second time. "
                             "For programs.")
    # For a program (AGENTS.md; the shapes stand above ORDER_LIST_KIND, common).
    parser.add_argument("--only", metavar="LIST", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--quick", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--auto-repair-jbrd", action="store_true",
                        help="[JXL -> JPEG lossless, djxl >= 0.12] when "
                             "--reconstruct_jpeg fails (the v2.0.0-v2.0.3 jbrd "
                             "marker damage), repair a COPY of the JXL and "
                             "decode from it — the JXL itself is never "
                             "modified (heal the archive with --repair-jbrd). "
                             "The recovered JPEG has identical image data but "
                             "re-serialized XMP, so the delete gate never "
                             "deletes that JXL in the same run.")
    parser.add_argument("--compress-metadata", action="store_true",
                        help="[JPEG -> JXL] store the copied EXIF/XMP Brotli-"
                             "compressed (a few KB smaller per photo) instead of "
                             "plain; IrfanView then shows no EXIF, and "
                             "--repair-jbrd leaves the EXIF layout alone. Same "
                             "as COMPRESS_METADATA_BOXES = True.")
    parser.add_argument("--jpeg-orientation", type=str, default=None,
                        choices=["original", "upright"],
                        help="[JXL -> JPEG] A JXL whose photo was a rotated JPEG comes "
                             "back as the camera wrote it (original: the stored pixel "
                             "order and the original EXIF Orientation; needs "
                             "ImageMagick) or turned upright with Orientation 1 "
                             "(upright). Default: script setting JPEG_ORIENTATION. "
                             "PNG and TIFF outputs are always upright.")
    # Round 127: what to do with a photo that does not become a perfect JXL
    # (docs/guide_complete_destination.md).
    _imp = parser.add_argument_group(
        "Photos that do not become a perfect JXL",
        "COPY the ORIGINAL into the JXL's folder (same name, its own extension); "
        "its source is never deleted, also in a run that deletes. Default: list "
        "them only.")
    _imp.add_argument("--on-imperfect", choices=("list", "complete", "all"), default=None,
                      help="list: name them only (default: the script's ON_IMPERFECT, "
                           "'list'); complete: send the original when part of the "
                           "picture is left out or there is no JXL; all: also when "
                           "only metadata is left out")
    _imp.add_argument("--on-left-out", choices=("list", "send"), default=None,
                      help="only metadata left out: list or send (default: "
                           "what --on-imperfect says)")
    _imp.add_argument("--on-content-out", choices=("list", "send"), default=None,
                      help="part of the picture left out: list or send "
                           "(default: what --on-imperfect says)")
    _imp.add_argument("--on-failed", choices=("list", "send"), default=None,
                      help="no JXL: an unexpected metadata difference, the pixel check, "
                           "a damaged or unsupported source: list or send (default: "
                           "what --on-imperfect says)")

    return parser


# Script settings for every global the CLI mutates, captured at import (after
# every setting above is defined). main() restores THESE at entry — not
# hardcoded literals — so a setting edited at the top of this file survives
# while a previous in-process run's flags do not (round 43).
_RUN_DEFAULTS = {
    "_LINKS": None,
    "EXPORT_MARKER": EXPORT_MARKER,
    "EXPORT_JPEG_SUBFOLDER": EXPORT_JPEG_SUBFOLDER,
    "EXPORT_JPEG_FOLDER": EXPORT_JPEG_FOLDER,
    "AUTO_REPAIR_JBRD": AUTO_REPAIR_JBRD,
    "COMPRESS_METADATA_BOXES": COMPRESS_METADATA_BOXES,
    "JPEG_ORIENTATION": JPEG_ORIENTATION,
    "DELETE_CONFIRM": DELETE_CONFIRM,
    "DELETE_SOURCE": DELETE_SOURCE,
    "DELETE_SKIPPED": DELETE_SKIPPED,
    "PROVENANCE_CHECK": PROVENANCE_CHECK,
    "OVERWRITE_GUARD": OVERWRITE_GUARD,
    "UNDATED_OTHER_SCENE": UNDATED_OTHER_SCENE,
    "NEW_EXPORT": NEW_EXPORT,
    "STORE_MD5": STORE_MD5,
    "TEMP2_DIR": TEMP2_DIR,
}


_work_dir_problem = _common._work_dir_problem
_percent_temp_problem = _common._percent_temp_problem
_work_dir_in_input_problem = _common._work_dir_in_input_problem
_long_temp_problem = _common._long_temp_problem


def _configure_run(parser, args):
    """The configuration step of main(), moved here unchanged (refactor plan 261113, A3):
    the flags into the run's settings, the command-line checks, the command this
    run is (transcode, convert, auto) and the tool checks. setup_logger runs in
    each cmd_*."""
    global ALLOW_UPSCALE, LABEL_QUALITY, RESIZE_MODE, RESIZE_VALUE, SHARPEN, SHARPEN_GAIN, SHARPEN_SIGMA, SHARPEN_THRESHOLD
    global _COLOUR_DERIVATIVE, LABEL_BITS, _PNG_DEPTH_FROM_MASTER
    if args.resize_long is not None:
        if args.resize_long <= 0:
            parser.error("--resize-long must be a positive number of pixels")
        RESIZE_MODE, RESIZE_VALUE = "long", args.resize_long
    elif args.resize_short is not None:
        if args.resize_short <= 0:
            parser.error("--resize-short must be a positive number of pixels")
        RESIZE_MODE, RESIZE_VALUE = "short", args.resize_short
    elif args.resize_percent is not None:
        if args.resize_percent <= 0:
            parser.error("--resize-percent must be positive")
        if args.resize_percent > 100 and not args.allow_upscale:
            parser.error("--resize-percent > 100 would upscale; add --allow-upscale "
                         "to allow it")
        RESIZE_MODE, RESIZE_VALUE = "percent", args.resize_percent
    ALLOW_UPSCALE = bool(args.allow_upscale)
    if args.allow_upscale and RESIZE_MODE is None:
        print("WARNING: --allow-upscale has no effect without --resize-long/"
              "--resize-short/--resize-percent: nothing to enlarge.")
    SHARPEN = args.sharpen
    # A JPEG derivative records its quality in the recipe, so a new quality
    # re-derives it like a new size does (PNG: no quality).
    LABEL_QUALITY = (args.quality if (args.format or "jpeg").lower() in ("jpeg", "jpg")
                     else None)
    # The owner's decision #25: a PNG with no --bit-depth typed follows its
    # master's depth (_png_output_depth). The planning compares the depth of
    # an existing derivative only with a TYPED one (A-065, _recipe_changed).
    _png_run = (args.format or "").lower() == "png"
    LABEL_BITS = args.bit_depth if _png_run else None
    _PNG_DEPTH_FROM_MASTER = _png_run and args.bit_depth is None
    SHARPEN_SIGMA = args.sharpen_sigma
    SHARPEN_GAIN = args.sharpen_gain
    SHARPEN_THRESHOLD = args.sharpen_threshold
    # --to-srgb becomes icc_profile 'sRGB' only later in main(): read both
    # (review S1 — with --to-srgb alone, a --sync re-run refused its own copy).
    _COLOUR_DERIVATIVE = bool(args.icc_profile or getattr(args, "to_srgb", False))
    if SHARPEN == "none" and any(v is not None for v in
                                 (args.sharpen_sigma, args.sharpen_gain,
                                  args.sharpen_threshold)):
        print("WARNING: --sharpen-sigma/--sharpen-gain/--sharpen-threshold have no "
              "effect without --sharpen screen|print.")

    if not args.input.exists():
        # exit 2 like the other three (usage error)
        parser.error(f"input path does not exist: {args.input}")

    if args.workers < 1:
        # A usage error, exit 2 with argparse's usage, like every other
        # out-of-range flag and like the other three scripts (A-138, the
        # owner's P-35, 2.31.1-dev12: it exited 1).
        parser.error("--workers must be >= 1")

    # A-088: the staging folder or TEMP_DIR inside the input tree — before
    # the staging folder is made below.
    _why = _work_dir_in_input_problem(
        args.input, ("the staging folder", args.staging or TEMP2_DIR), ("TEMP_DIR", TEMP_DIR))
    if _why:
        parser.error(_why)

    # A DRY RUN validates without CREATING: a simulation that leaves a new
    # folder on disk is not a simulation. It never writes into staging, so
    # checking an existing path is enough there.
    if args.staging is not None:
        _stg = Path(args.staging)
        try:
            if args.dry_run:
                if _stg.exists() and not _stg.is_dir():
                    print(f"ERROR: staging directory is not a directory: {args.staging}")
                    sys.exit(1)
            else:
                _stg.mkdir(parents=True, exist_ok=True)
                _why = _common._takes_no_file(_stg)
                if _why:
                    raise OSError(_why)
        except OSError as e:
            print(f"ERROR: staging directory is not usable: {args.staging} ({e})")
            sys.exit(1)

    # TEMP_DIR and the script-set staging (TEMP2_DIR) are checked up front
    # like in the other three backends: a TEMP_DIR that does not exist used to
    # fail every file mid-run at its first tempfile (and a dry run's marker
    # reads with it). --staging was validated just above.
    for _wd_path, _wd_label, _wd_dry in (
            (TEMP_DIR, "TEMP_DIR", True),
            (TEMP2_DIR if args.staging is None else None, "TEMP2_DIR (staging)", False)):
        _why = _work_dir_problem(_wd_path, _wd_label, args.dry_run, _wd_dry)
        if _why:
            parser.error(_why)
    # A '%' in the temp folder: ExifTool cannot keep its own files there.
    _why = _percent_temp_problem(TEMP_DIR)
    if _why:
        parser.error(_why)

    # --decode only makes sense for JXL inputs; reject it for other single
    # files instead of silently misrouting (e.g. djxl on a PNG).
    if args.decode and args.input.is_file() and args.input.suffix.lower() != '.jxl':
        print(f"ERROR: --decode requires a .jxl input (got {args.input.name})")
        sys.exit(1)

    # --force-transcode means "encode this JPEG to JXL". On a non-JPEG file it
    # used to fail once per file deep inside the worker; reject it up front.
    if (args.force_transcode and not args.decode and args.input.is_file()
            and args.input.suffix.lower() not in JPEG_EXTS):
        print(f"ERROR: --force-transcode requires a JPEG input "
              f"(got {args.input.name}). Use --force-convert for JXL/PNG inputs.")
        sys.exit(2)

    # Range checks the encoder has done all along. Without them --distance 99
    # and --quality 500 sailed through argparse and failed inside cjxl/djxl
    # once PER FILE, with the real cause named nowhere. Exit 2 = "aborted /
    # invalid arguments", matching the documented exit-code table.
    if not 0 <= args.distance <= 25:
        print("ERROR: --distance must be between 0 and 25")
        sys.exit(2)
    if not 1 <= args.quality <= 100:
        print("ERROR: --quality must be between 1 and 100")
        sys.exit(2)

    # Normalize format: jpg -> jpeg
    if args.format == "jpg":
        args.format = "jpeg"

    # Apply configurable export marker before resolving outputs
    global EXPORT_MARKER, EXPORT_JPEG_SUBFOLDER, EXPORT_JPEG_FOLDER, DELETE_CONFIRM, DELETE_SKIPPED, DELETE_SOURCE, PROVENANCE_CHECK, AUTO_REPAIR_JBRD, STORE_MD5, OVERWRITE_GUARD
    global COMPRESS_METADATA_BOXES, JPEG_ORIENTATION
    # Each global was restored to its SCRIPT setting at the top of main()
    # (_RUN_DEFAULTS); the flags override it here, one way.
    if args.export_marker is not None:
        # `is not None` (#433): --export-marker "" means "export NOTHING".
        EXPORT_MARKER = args.export_marker
    if args.answer is not None and args.only is None and not (args.repair_jbrd and args.dry_run):
        parser.error("--answer only goes with --repair-jbrd --dry-run")
    _common._order_words(parser, args, "repair_jbrd")
    if args.auto_repair_jbrd:
        AUTO_REPAIR_JBRD = True
    if args.compress_metadata:
        COMPRESS_METADATA_BOXES = True
    if args.jpeg_orientation is not None:
        JPEG_ORIENTATION = args.jpeg_orientation
    if args.export_subfolder is not None:
        EXPORT_JPEG_SUBFOLDER = args.export_subfolder
    if args.export_jpeg_folder is not None:
        EXPORT_JPEG_FOLDER = args.export_jpeg_folder.strip()
    if args.delete_confirm_off:
        DELETE_CONFIRM = False
    if args.delete_source:
        DELETE_SOURCE = True
    if args.delete_skipped:
        DELETE_SKIPPED = True
    if args.provenance is not None:
        PROVENANCE_CHECK = args.provenance
    if args.no_overwrite_guard:
        OVERWRITE_GUARD = False
    _common._set_undated(_G, parser, args)
    _set_new_export(parser, args)
    # AFTER both flags are applied: checked before --no-overwrite-guard was
    # read, the combination slipped through and a JPEG was converted and
    # deleted with the guard off (review 261013).
    if not OVERWRITE_GUARD and DELETE_SOURCE:
        # setup_logger() runs inside each cmd_*: print, like the neighbouring
        # validations.
        print("ERROR: The overwrite guard is off (--no-overwrite-guard or "
              "OVERWRITE_GUARD = False) and this run deletes sources "
              "(--delete-source). That combination can overwrite the only "
              "copy of another photo and then delete the file that could "
              "rebuild it, so it is refused. Turn the guard back on for "
              "delete runs.")
        sys.exit(2)
    if args.no_md5:
        STORE_MD5 = False

    if DELETE_SKIPPED and not DELETE_SOURCE:
        print("WARNING: --delete-skipped has no effect without --delete-source: it only "
              "widens which sources the deletion covers. Nothing will be deleted.")
    elif DELETE_SKIPPED:
        # The strength of this flag depends entirely on the direction, and the
        # difference is big enough that it has to be said out loud. setup_logger()
        # runs inside each cmd_*, so print() is the right channel here.
        print("NOTE: --delete-skipped will delete sources whose output already exists.")
        print("      Lossless JPEG<->JXL: provenance is PROVEN against checksums.md5 "
              "(the stored hash must match).")
        print("      LOSSY directions (JXL -> JPEG/PNG, lossy encodes): the existing "
              "output must carry")
        print("      THIS source's provenance marker (an unrelated file with the same "
              "name keeps the source).")

    if (args.provenance is not None and not DELETE_SOURCE
            and not (args.sync or args.overwrite)):
        # The --provenance flag is only READ when an existing output is about
        # to be overwritten (--sync/--overwrite, _foreign_overwrite_filter) or
        # a source deleted (--delete-source). This script's default skips every
        # existing output, so armed alone it would sit silently inert while the
        # user believed their archive was guarded — say so (round-39 #413).
        print("WARNING: --provenance has no effect without --delete-source, --sync "
              "or --overwrite: it only checks an existing output's provenance "
              "before that output is overwritten or its source deleted. Nothing "
              "will be checked.")

    # Handle --to-srgb shortcut
    if args.to_srgb:
        args.icc_profile = 'sRGB'
    # Built-in profile names, any case ("srgb", "AdobeRGB", "adobe"...). A
    # lower-case "srgb" used to reach magick as a FILE name and fail per file.
    if args.icc_profile and args.icc_profile.strip().lower() in _ICC_ALIASES:
        args.icc_profile = _ICC_ALIASES[args.icc_profile.strip().lower()]
    elif args.icc_profile and not Path(args.icc_profile).is_file():
        parser.error(f"--icc-profile: not sRGB, AdobeRGB, or an existing file: "
                     f"{args.icc_profile}")
    elif args.icc_profile:
        # A conversion TARGET must be invertible. An input (scanner/camera)
        # profile with A2B tables and no B2A cannot be converted INTO
        # faithfully — the "keep" path already refuses it per file, and the
        # recompressor's --output-icc refuses it up front, like this.
        try:
            _target_bytes = Path(args.icc_profile).read_bytes()
        except OSError as e:
            parser.error(f"--icc-profile {args.icc_profile}: cannot read it ({e})")
        if _icc_a2b_only(_target_bytes):
            parser.error(f"--icc-profile {args.icc_profile}: this profile has A2B "
                         f"tables but no B2A (an input/scanner profile), so nothing "
                         f"can be converted INTO it faithfully — pick an output/"
                         f"working space profile (sRGB, AdobeRGB, ProPhoto, ...)")

    # Determine command
    cmd, auto_decode, reason = determine_command(args.input, args.force_transcode, 
                                                  args.force_convert)

    if cmd == "error":
        print(f"ERROR: {reason}")
        sys.exit(1)

    # ICC conversion is only applied by the CONVERT (re-encode) paths. The
    # lossless transcode recovers the original bytes, so --to-srgb /
    # --icc-profile has nothing to convert there; saying nothing made the flag
    # look honored. Only the pure "transcode" route gets the warning: "auto"
    # converts the JXL pairs WITH the profile (cmd_auto), so the flag is not
    # dead there — its JPEG archives included since rc7 (A3: they go to the
    # convert group with the conversion, like a resize). A folder with
    # --decode is routed to the transcode path too (_route): warned the same
    # (the rc7 review's N1: it recovered ProPhoto archives without a word).
    if args.icc_profile is not None and _route(cmd, auto_decode, args)[0] == "transcode":
        print("WARNING: --to-srgb/--icc-profile has no effect on the lossless "
              "transcode path (the original bytes are recovered). Use "
              "--force-convert for a color-managed re-encode.")

    # A jbrd-carrying JXL is always routed to the LOSSLESS transcode decode,
    # which by definition reproduces the original JPEG — --format/--bit-depth
    # only reach the lossy convert decoder, so the usage example
    # `photo.jxl --format png` silently returned a JPEG (2026-09-21 audit,
    # item 22). The routing itself is correct (jbrd MUST go through
    # transcode), so say the flags are ignored instead of pretending.
    if (cmd == "transcode" and auto_decode and args.input.is_file()
            and (args.format is not None or args.bit_depth is not None)):
        print("WARNING: this JXL carries a jbrd box: the lossless recovery "
              "path always writes the ORIGINAL JPEG, so --format/--bit-depth "
              "are ignored. Use --force-convert for PNG or other re-encoded "
              "output.")

    # Set default mode based on command if not specified
    if args.mode is None:
        if cmd == "transcode":
            args.mode = TRANSCODE_DEFAULT_MODE  # 0 = in-place
        else:
            args.mode = CONVERT_DEFAULT_MODE     # 0 = in-place
    _why = _common._aside_input_problem(args.input, DELETE_SOURCE,
                                        args.repair_jbrd or NEW_EXPORT == "replace",
                                        output=args.output)
    if _why:
        parser.error(_why)
    if args.keep_folders:
        _why = _common._keep_folders_problem(args.mode, args.input, args.output, DELETE_SOURCE)
        if _why:
            parser.error(_why)

    # --export-jpeg-folder is checked once the mode is known: one plain name,
    # not the marker, not the input subfolder (the same rule as the encoder's
    # and the recompressor's --export-jxl-folder).
    if args.export_jpeg_folder is not None:
        if args.mode in (6, 7):
            _why = _validate_export_folder_name(
                EXPORT_JPEG_FOLDER, EXPORT_MARKER,
                EXPORT_JPEG_SUBFOLDER if args.mode == 7 else "")
            if _why:
                parser.error(f"--export-jpeg-folder: {_why}")
        else:
            print(f"WARNING: --export-jpeg-folder only applies to modes 6/7 — ignored "
                  f"in mode {args.mode}.")

    # Mode 1 always writes to <source folder>/<subfolder>/, so an output
    # positional is silently discarded. Accepting it without a word looked like
    # the destination had been honored. Same warning the encoder and decoder
    # have had since v1.9.3; this script never got it.
    if args.mode == 1 and args.output is not None:
        # Naming the folder is the point of the warning, so it must not guess.
        # `auto_decode` alone was wrong: determine_command returns it False for
        # the CONVERT command even when converting a JXL ("JXL without jbrd:
        # convert (lossy decode)"), so a lossy JXL -> JPEG run was told
        # converted_jxl/ while it writes recovered_jpeg/.
        #
        # And for a DIRECTORY input the convert direction is not knowable here
        # at all: cmd_convert scans first and falls back to from_jxl only when
        # the folder holds no JPEG/PNG. Say so rather than pick one.
        if cmd == "transcode":
            _folder = (RECOVERED_JPEG_FOLDER if auto_decode else CONVERTED_JXL_FOLDER) + "/"
        elif _convert_folder_name(args):
            # --output-name, else CONVERT_OUTPUT_FOLDER, in convert 1/3
            _folder = _convert_folder_name(args) + "/"
        elif args.input.is_file() or args.decode:
            _dec = args.decode or args.input.suffix.lower() == ".jxl"
            _folder = (RECOVERED_JPEG_FOLDER if _dec else CONVERTED_JXL_FOLDER) + "/"
        else:
            _folder = (f"{CONVERTED_JXL_FOLDER}/ or {RECOVERED_JPEG_FOLDER}/, "
                       f"whichever this folder's content selects")
        print(f"WARNING: --mode 1 ignores the output folder ({args.output}): outputs go "
              f"to <source folder>/{_folder}. Use --mode 2 to write everything into "
              f"one folder.")

    # Modes 3-8 compute their destinations from each source's folder; only
    # modes 0 and 2 honor an output positional (the recompressor's rule).
    # Accepting it without a word made the flag look honored — a dry run
    # showed a clean plan while every output went to the mode's own layout.
    if args.mode not in (0, 1, 2) and args.output is not None:
        print(f"WARNING: the output positional is only honored in modes 0 and 2 "
              f"(mode {args.mode} computes its own folders) — ignoring it")

    # Modes 6/7 anchor on an EXPORT folder and scan recursively; over a single
    # FILE the scan yields nothing and the run exits 0 having done nothing.
    if args.mode in (6, 7) and args.input.is_file():
        print(f"ERROR: --mode {args.mode} needs a DIRECTORY: it scans the folder "
          f"tree for the export marker. Got a file.")
        sys.exit(2)

    # Repair mode: audit/fix broken jbrd reconstruction. Routed before the
    # FULL tool check below because it neither converts nor cares about the
    # input's file type; it only needs djxl >= 0.12 and exiftool — requiring
    # cjxl too refused a repair on a machine that can perfectly well run one.
    if args.repair_jbrd:
        if args.answer is not None:
            args.answer = os.path.abspath(args.answer)
            _kind = (_common.ORDER_QUICK_KIND if args.quick else
                     None if args.only is None else _common.ORDER_ANSWER_KIND)
            _why = (_common._answer_file_problem(args.answer, _kind) if _kind else
                    _answer_out_problem(args.answer))
            if _why:
                parser.error(f"--answer: {_why}")
        if args.quick:
            setup_logger()
            _mend_cut_exports(args, False, True)
            sys.exit(_common._order_quick_look(_G, args))
        if not _tool_at_least("djxl", 0, 12):
            print("ERROR: --repair-jbrd requires djxl >= 0.12 "
                  "(djxl --reconstruct_jpeg)")
            sys.exit(2)
        if shutil.which(_get_exiftool_cmd()) is None:
            print("ERROR: --repair-jbrd requires exiftool in PATH")
            sys.exit(1)
        code = cmd_repair_jbrd(args) if args.only is None else cmd_order(args)
        _common._aside_mend_again(_G, _CUT_EXPORTS)
        sys.exit(max(code, 1) if _CUT_EXPORTS.get("stays") and not args.dry_run else code)

    # Resize/sharpening write a DERIVATIVE: it never replaces or deletes its
    # source, and the lossless JPEG recovery cannot shape pixels (the original
    # bytes are reproduced verbatim). A lone --delete-skipped deletes nothing
    # (the warning above): never refused for it (rc8, Fable's S3).
    if _is_derivative() and DELETE_SOURCE:
        parser.error("--resize-*/--sharpen write a DERIVATIVE: it never replaces "
                     "or deletes its source — drop --delete-source/--delete-skipped")
    # A colour conversion is a derivative too (W6/T4 of the 2026-10-08 audit):
    # an sRGB JPEG of a 16-bit wide-gamut master is not a replacement for it.
    # The recompressor's --output-icc never deletes, and the wrapper's
    # manifest already suppressed --delete-source for an OutputICC row — while
    # this direct route converted the gamut and deleted the master. Only the
    # transcode route ignores the profile (the original bytes come back).
    if args.icc_profile and cmd != "transcode" and DELETE_SOURCE:
        parser.error("--icc-profile/--to-srgb writes a colour-converted DERIVATIVE: "
                     "it never deletes its source — drop --delete-source/"
                     "--delete-skipped (or the conversion)")
    # T-B (owner's option 1): an explicit lossy decode never deletes the JXL —
    # a JPEG is lossy, and an 8-bit PNG may be a degraded copy (per file, the
    # gates keep those too: _lossy_decode_keep_reason).
    if (cmd == "convert" and args.decode and DELETE_SOURCE
            and ((args.format or "jpeg") in ("jpeg", "jpg")
                 or (args.bit_depth or PNG_DEFAULT_BIT_DEPTH) != 16)):
        parser.error("a JXL -> JPEG (or 8-bit PNG) conversion is not a copy of the JXL: "
                     "it never deletes its source — drop --delete-source/"
                     "--delete-skipped, decode to a 16-bit PNG (say --format png: "
                     "--format jpeg with --bit-depth 16 is still read as a JPEG "
                     "request here), or use --force-transcode "
                     "for the bit-exact recovery of JPEG archives")
    if _is_derivative() and (cmd == "transcode" or (cmd == "auto" and args.decode)):
        parser.error("a bit-exact JPEG reconstruction cannot be resized/sharpened — "
                     "drop --force-transcode/--decode (or the resize/sharpening flags)")

    # Round 127: what this run sends (--on-imperfect), once DELETE_SOURCE,
    # DELETE_SKIPPED and OVERWRITE_GUARD are final; never with a derivative.
    _configure_sending(parser, args,
                       derivative=bool(_is_derivative() or _COLOUR_DERIVATIVE))

    # Required tools, once, before any cmd_* runs. Without it a missing
    # cjxl/djxl/exiftool turns into N cryptic per-file FileNotFoundError
    # instead of one clear message. (setup_logger() runs inside each cmd_*,
    # so print() is the right channel here.)
    if not args.dry_run:
        _missing = [n for n in ("cjxl", "djxl") if shutil.which(n) is None]
        if shutil.which(_get_exiftool_cmd()) is None:
            _missing.append("exiftool")
        if _missing:
            print(f"ERROR: required tool(s) not found in PATH: {', '.join(_missing)}")
            print("  libjxl (cjxl/djxl): https://github.com/libjxl/libjxl/releases")
            print("  exiftool:           https://exiftool.org")
            print(f"  or choose a copy:   {_common._setup_command()}")
            sys.exit(1)
        # (0, 11, 2), not (0, 11): the message has always named 0.11.2 as the
        # minimum, and the encoder and decoder both test the patch level. This
        # copy tested only major.minor, so 0.11.0 and 0.11.1 passed in silence
        # HERE and were warned about by the other two.
        for _exe in ("cjxl", "djxl"):
            _v = _tool_version(_exe)
            if _v is not None and _v[:3] < (0, 11, 2):
                print(f"WARNING: {_exe} {'.'.join(map(str, _v))} is older than the "
                      f"supported minimum (0.11.2); conversions may fail in "
                      f"confusing ways. https://github.com/libjxl/libjxl/releases")
    return cmd, auto_decode


def _aside_pairs(args, route):
    """(sources, pairs, copies): every JPEG a run with these arguments finds,
    each with the JXL it is kept in, and the ones left out as exports of a
    master. Two photos on one JXL name end the run (exit 2), a PNG and a JPEG
    too. Photos to be deleted for good: the ones their folder's journal names."""
    if "erase" in _ASIDE:
        pairs = [(Path(e["source"]), Path(e["outputs"][0]))
                 for e in _ASIDE["erase"]["photos"].values() if len(e["outputs"]) == 1]
        return [f for f, _o in pairs], pairs, set()
    if route == "auto":
        jpegs, pngs, _jxls = _auto_sources(args)
    else:
        jpegs, pngs = _transcode_sources(args, False)[0], []
    pairs = [(f, _planned_output(f, args, lossless=True)) for f in jpegs]
    pairs = [(f, o) for f, o in pairs if o is not None]
    left = pairs if args.input.is_file() else _drop_derivative_pairs(pairs, args.mode)
    beside = [(f, _planned_output(f, args, lossless=False)) for f in pngs]
    if beside:
        beside = _drop_derivative_pairs([(f, o) for f, o in beside if o is not None], args.mode)
    _common._aside_duplicates(_G, args, left + beside)
    copies = {str(f) for f, _o in pairs} - {str(f) for f, _o in left}
    return jpegs, pairs, copies


def _aside_erase_others(pairs, args) -> set:
    """For the look before a delete for good: the JPEGs whose JXL is another
    file than when they were set aside AND gives another JPEG back by now (that
    of a newer export). Only such JXLs are rebuilt here; one that cannot be is
    left to the delete's own proof."""
    from concurrent.futures import ThreadPoolExecutor

    def other(pair):
        photo = _ASIDE["erase"]["photos"][_common._np_key(pair[0])]
        try:
            if not _common._aside_jxl_touched(photo, pair[1]):
                return False
        except OSError:
            return False
        data = _jxl_rebuilt_jpeg(pair[1])
        return bool(data) and hashlib.sha256(data).hexdigest() != photo["sha256"]
    found = set()
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {pool.submit(other, p): str(p[0]) for p in pairs}
        try:
            for fut in _as_completed(futures):
                if fut.result():
                    found.add(futures[fut])
        except BaseException:               # a Ctrl+C in the look stops at once
            pool.shutdown(wait=False, cancel_futures=True)
            raise
    return found


def _aside_judge(args, route) -> list:
    """For --set-aside-look and --set-aside: what may be asked of each JPEG of
    this run (of the listed ones in a press). No JPEG is read whole but one
    that is newer than its JXL. A why that is empty is no proof: that is the
    delete gate's, at the press (_delete_transcoded_sources)."""
    listed = _ASIDE.get("listed")
    jpegs, pairs, copies = _aside_pairs(args, route)
    others = _aside_erase_others(pairs, args) if "erase" in _ASIDE and listed is None else ()
    if listed is not None:
        jpegs = [f for f in jpegs if _common._np_key(f) in listed]
        pairs = [(f, o) for f, o in pairs if _common._np_key(f) in listed]
    outs = {str(f): o for f, o in pairs}
    _refuse_another_photo([p for p in pairs if str(p[0]) not in copies],
                          lambda s, o: should_process(s, o, True, False), True, args.workers)
    entries = []
    for f in jpegs:
        out = outs.get(str(f))
        e = {"source": f, "kind": "jpeg", "outputs": [out] if out is not None else [], "why": "",
             "words": "", "distance": None, "proof": "same_file"}
        entries.append(e)
        state = _path_state(out) if out is not None else None
        if out is None:
            e["why"] = "not_in_plan"
        elif str(f) in copies:
            e["why"] = "made_from_master"
        elif state == _PATH_ABSENT:
            e["why"] = "not_converted"
        elif state != _PATH_PRESENT:
            e["why"] = "cannot_tell"
        elif str(f) in _OTHER_PHOTOS:
            e["why"] = "other_photo"
        else:
            jbrd = _jbrd_box_state(out)
            if jbrd is not True:
                e["why"] = "cannot_tell" if jbrd is None else "not_lossless"
            elif not _verify_file_integrity(out):
                e["why"] = "jxl_damaged"
            elif str(f) in others:
                e["why"] = "other_photo"
            elif should_process(f, out, True, False):
                # Newer than its JXL: exported again, or a new date only.
                try:
                    if md5_of_file(f) != read_md5_db(out):
                        e["why"] = "exported_again"
                except OSError:
                    e["why"] = "unreadable"
    return entries


def _aside_prove(entries) -> None:
    """The delete gate, as it is, over these JPEGs, whose JXLs are all there
    already. The ones it proves leave through _let_source_go."""
    global DELETE_SOURCE, DELETE_SKIPPED
    from concurrent.futures import ThreadPoolExecutor

    def one(e):
        src, out = e["source"], e["outputs"][0]
        _delete_transcoded_sources([(str(src), "skipped", str(out), None)], [(src, out, out)],
                                   set(), False, False)
    _ASIDE["bytes_proven"] = lambda e, digest: (
        _ASIDE.get("rebuilt", {}).get(_common._np_key(e["source"])) == digest.hexdigest())
    before = DELETE_SOURCE, DELETE_SKIPPED
    DELETE_SOURCE = DELETE_SKIPPED = True
    try:
        with ThreadPoolExecutor(max_workers=max(1, _ASIDE["workers"])) as pool:
            try:
                for fut in _as_completed([pool.submit(one, e) for e in entries]):
                    fut.result()
            except BaseException:       # a second Ctrl+C stops at once
                pool.shutdown(wait=False, cancel_futures=True)
                raise
    finally:
        DELETE_SOURCE, DELETE_SKIPPED = before


def _aside_here(args, cmd, auto_decode) -> int:
    """A look or a press, in the place of the conversion."""
    setup_logger()
    route, decode = _route(cmd, auto_decode, args)
    if route == "transcode" and not decode or route == "auto":
        if "erase" not in _ASIDE:
            _mend_cut_exports(args, True, "listed" not in _ASIDE)
        _source_identity.clear()
        entries = _aside_judge(args, route)
    else:
        _common._aside_refused_whole(_G, args, "route", "only JPEGs packed without loss can be "
                                     "set aside, not what this run converts")
        return 2
    if "listed" in _ASIDE:
        if not _tool_at_least("djxl", 0, 12):
            _common._aside_refused_whole(_G, args, "tools", "djxl 0.12 or newer not found: "
                                         "without it no JPEG can be proven")
            return 2
        for e in entries:
            _record_source_identity(e["source"])
        _ASIDE["workers"] = args.workers
    _reset_abort()
    with _ctrl_c_finishes_the_run():
        code = _common._aside_finish(_G, args, entries, _aside_prove)
    _common._aside_mend_again(_G, _CUT_EXPORTS)
    if _CUT_EXPORTS.get("stays") and "listed" in _ASIDE:
        code = max(code, 1)
    if "look" in _ASIDE:
        _ASIDE.clear()          # nothing of a look is left for another run here
    return code


def main():
    _utf8_console()      # before argparse or the early checks print anything (#661)
    _aside_word = _common._aside_command(sys.argv[1:])
    if _aside_word:
        sys.exit(_common._aside_main(_G, main, _aside_word))
    parser = build_parser()
    args = parser.parse_args()
    if args.serve:
        parser.error("--serve runs the serve loop: start the script itself with it")
    _common._absolute_io(args)      # A-066: never a relative path past here
    _common._aside_begin(_G, parser, args)
    # A TMP of 261 characters or more: every program this run would start
    # hangs (#689), so it is refused before the first one.
    _why = _long_temp_problem()
    if _why:
        parser.error(_why)
    # The programs chosen in jxl-photo, or none at all (round 131).
    _why = _common._use_chosen_programs(Path(__file__).resolve().parent, __file__)
    if _why:
        parser.exit(2, f"ERROR: {_why}\n")
    if "magick" in _common._CHOSEN:
        globals()["MAGICK_AVAILABLE"] = True      # worked out at import, before the choice

    # Every run-scoped global starts from its SCRIPT setting (captured at
    # import) — a second main() in the same process used to inherit the first
    # run's armed flags (the one-way `if args.x:` pattern). Import-time values,
    # never hardcoded literals: a setting the user edited at the top of this
    # file (EXPORT_MARKER, DELETE_CONFIRM, TEMP2_DIR, ...) stays in force.
    for _gname, _gvalue in _RUN_DEFAULTS.items():
        globals()[_gname] = _gvalue
    _common._aside_settings(_G)
    _DERIVED_INPUT_LABELS.clear()       # per run (_drop_derivative_pairs)
    _ORIGIN_UNREAD.clear()              # per run (the delete gate, W3)
    _EDITED_REPLACED.clear()            # per run (Q1's recap)
    _UNOPENABLE_NAMES_SAID.clear()      # per run (A-098)
    _RECOVERED_TWIN_PROOFS.clear()      # per run (A-058's proof, R8c)
    _CODESUM_NONE.clear()               # per run (round 115)
    _METADATA_LEFT_OUT.clear()
    _reset_not_perfect()
    _PIXEL_VERDICTS.clear()
    _OTHER_PHOTOS.clear()               # per run (round 130)
    _OVER_UNASKED.clear()
    _SKIPS.clear()
    _NEW_EXPORTS.clear()                # per run
    _NEW_EXPORT_STEP.update(others=(0, 0), yes=None)
    _CUT_EXPORTS.clear()
    _UNFINISHED_EXPORTS.clear()
    _CHECKSUMS_STUCK.clear()
    _ASIDE_RUN.clear()
    _METADATA_LEFT_OUT_FILES.clear()
    _METADATA_UNEXPECTED_FILES.clear()
    _XMP_BY_NAME.clear()
    _EXIF_BY_TAG.clear()
    # A run that records nothing reports nothing: never the totals and the
    # failures of the run before it in the same process (a --serve job).
    record_summary()

    global RESIZE_MODE, RESIZE_VALUE, ALLOW_UPSCALE
    global SHARPEN, SHARPEN_SIGMA, SHARPEN_GAIN, SHARPEN_THRESHOLD, LABEL_QUALITY
    global _COLOUR_DERIVATIVE, LABEL_BITS, _PNG_DEPTH_FROM_MASTER
    RESIZE_MODE = None
    RESIZE_VALUE = None
    ALLOW_UPSCALE = False
    SHARPEN = "none"
    LABEL_QUALITY = None
    LABEL_BITS = None
    _PNG_DEPTH_FROM_MASTER = False
    _COLOUR_DERIVATIVE = False
    SHARPEN_SIGMA = None
    SHARPEN_GAIN = None
    SHARPEN_THRESHOLD = None
    _FORCE_REDERIVE.clear()

    # --resize-*/--sharpen: resolve to module globals (mutual exclusion is
    # charged by argparse itself; the positivity checks exit 2 like the other
    # argument errors).
    cmd, auto_decode = _configure_run(parser, args)
    if _ASIDE:
        sys.exit(_aside_here(args, cmd, auto_decode))
    _LET_GO["how"] = "delete" if DELETE_SOURCE else None

    # NOTE: --clean-staging runs inside each cmd_* (see _apply_staging_args),
    # not here: it needs the EFFECTIVE staging dir (which may come from the
    # TEMP2_DIR script setting, not just --staging) and it must never run on a
    # dry run — sweeping is a real deletion of the outputs the KEEP path
    # deliberately preserved for inspection.

    # Route to appropriate command. Each cmd_* returns a (errors, cancelled)
    # tuple so automation/wrappers can detect failures and user cancellations.
    # _route is the routing _planned_sources asks too: the convert direction
    # (a JXL input, or --decode), and an auto run with --decode is the
    # lossless recovery — JXL-only, jbrd-gated (non-jbrd files error out per
    # file instead of being silently lossy-converted).
    route, flag = _route(cmd, auto_decode, args)
    # #702: in place before the commands' planning, armed by their own
    # _reset_abort once the work starts — a Ctrl+C during the planning stops
    # at once (the second review of rc5, N3), one after it finishes the run.
    with _ctrl_c_finishes_the_run(armed=False):
        if route == "transcode":
            errors, cancelled = cmd_transcode(args, flag)
        elif route == "convert":
            errors, cancelled = cmd_convert(args, from_jxl=flag)
        elif route == "auto":
            # Auto-detect per-file for directories.
            errors, cancelled = cmd_auto(args)
        else:
            # Fallback - should not reach here
            print(f"ERROR: Unknown command state: {cmd}")
            sys.exit(1)

    _planned_outputs.clear()        # run-scoped (#615)
    _planned_source_ids.clear()     # run-scoped (A-017)
    if not cancelled:
        _common._aside_mend_again(_G, _CUT_EXPORTS)

    if _OTHER_PHOTOS:
        logger.warning(f"Refused, the output's name is another photo's: {len(_OTHER_PHOTOS)} "
                       f"file(s) (each one is listed; so at every run until one of the two is "
                       f"moved or renamed)")
        _run_summary["extras"][_common.SUMMARY_OTHER_PHOTO] = len(_OTHER_PHOTOS)
    if _unproven := _common._over_unproven(_G, _OVER_UNASKED, args.dry_run):
        _run_summary["extras"][_common.SUMMARY_UNPROVEN] = _unproven
    _run_summary["extras"].update((k, n) for k, n in {**_common._skip_extras(_SKIPS),
                                                      **_common._links_counts(_G)}.items() if n)
    _n_new = len(_NEW_EXPORTS) if args.dry_run else _ASIDE_RUN.get("count", 0)
    if _n_new:
        logger.info(f"Dry run: {_n_new} JXL(s) hold an older export and would be REPLACED: the "
                    f"old one is set aside" if args.dry_run else
                    f"New exports: {_n_new} JXL(s) replaced, the old ones set aside whole in "
                    f"'{_common.ASIDE_FOLDER}', each the only file that still gives an older "
                    f"JPEG back")
        _run_summary["extras"][_common.SUMMARY_NEW_EXPORT] = _n_new
        _n_data = (sum(bool(e["only_data"]) for e in _NEW_EXPORTS.values()) if args.dry_run
                   else _ASIDE_RUN.get("data", 0))
        if _n_data:
            _run_summary["extras"][_common.SUMMARY_NEW_DATA] = _n_data
    for _k, _label in (("back", _common.SUMMARY_PUT_BACK), ("stays", _common.SUMMARY_WAITING)):
        if _CUT_EXPORTS.get(_k):
            _run_summary["extras"][_label] = _CUT_EXPORTS[_k]

    # Emitted BEFORE the exits below: a run with failures is exactly the run the
    # wrapper most needs the summary from. A cancelled run recorded nothing, so
    # the wrapper sees no summary for that entry and labels it accordingly.
    if not cancelled:
        emit_summary_json(args.summary_json)

    if cancelled:
        sys.exit(3)

    # Whatever this run could not move out is still sitting on the staging
    # drive; saying so is what keeps the leak from being invisible. Reports the
    # EFFECTIVE directory: staging can come from the TEMP2_DIR script setting
    # with no --staging flag in sight.
    _report_staging_leftovers(TEMP2_DIR)

    # Exit 2 = aborted, and it outranks exit 1: a run that gave up early is not
    # the same event as a run that finished with some bad files, and automation
    # has to be able to tell them apart (the aborted one is worth retrying).
    # A Ctrl+C ends as the interrupt it was, after this summary (#702).
    _end_if_interrupted()
    if _aborted():
        sys.exit(2)

    # A dry run ends 0, whatever it says the real run would refuse.
    if (errors or _OTHER_PHOTOS or _CUT_EXPORTS.get("stays")
            or _common._links_wait(_G)) and not args.dry_run:
        sys.exit(1)

if __name__ == "__main__":
    _common._ctrl_c_stops_children(_G)      # C4
    if "--serve" in sys.argv[1:]:
        sys.exit(_common._serve(_G, main, sys.argv[1:]))
    try:
        main()
    except KeyboardInterrupt:       # after the summary of an interrupted run (#702)
        sys.exit(_common._interrupted_exit(_G))     # 130; a line if planning (A-150)
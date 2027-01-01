#!/usr/bin/env python3
"""
jxl_recompressor.py — Batch JPEG XL -> JPEG XL recompressor (smaller archives, same metadata)

Re-encodes JXL files at a new distance/effort with `cjxl in.jxl out.jxl`, keeping
everything this toolkit stamps into an archive: the base64 ICC (jxlphoto-iccprofile),
EXIF/XMP metadata, provenance markers (jxlphoto-*) and multi-page group markers.

If a JXL was written by this toolkit it carries its encoding parameters
("cjxl d=X e=Y" in XMP-dc:Description or EXIF Software). The recompressor reads
them and compares against the requested ones, so a choice that cannot gain
anything (same distance, or a LOWER distance than an already-lossy source) is
caught: the default policy then copies the original instead of paying a
generation of lossy re-encode for nothing.

Usage:
  py jxl_recompressor.py <input> [output] --mode 0-8 --distance 1.0 [--workers N]

Requirements:
  cjxl / djxl  ->  https://github.com/libjxl/libjxl/releases
  exiftool     ->  https://exiftool.org
  numpy + imagecodecs (only for --verify-roundtrip)
"""

import subprocess, os, tempfile, threading, logging, sys, shutil, uuid, hashlib, json
import struct, atexit
import math
import re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import time
from typing import Dict, Optional
import argparse

import numpy as np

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

# Module-level logger; setup_logger() replaces it with a configured instance when main() runs.
_LOGGER_NAME = "jxl_recompress"    # setup_logger (jxl_photo_common) reads it
logger = logging.getLogger(_LOGGER_NAME)


def _verify_jxl_integrity(*a, **k): return _common._verify_jxl_integrity(_G, *a, **k)


_same_file_bytes = _common._same_file_bytes
_run_with_ctrl_c_held = _common._run_with_ctrl_c_held


def _is_bare_codestream(path) -> bool:
    """A JXL with no container (FF 0A): another program's file — every output
    the toolkit writes is a container. A file that cannot be read: False."""
    try:
        with open(path, "rb") as f:
            return f.read(2) == b"\xff\x0a"
    except OSError:
        return False


def _verbatim_copy_verified(src, copy) -> bool:
    """A verbatim copy is proven by its bytes: the same size and MD5 as its
    source (rc8, Fable's S2). The box walk of _verify_jxl_integrity refuses a
    bare codestream by design — no output the toolkit WRITES is one — and so
    refused another program's JXL copied as it is (an error on every run); a
    container still gets the walk too."""
    if not _same_file_bytes(src, copy):
        return False
    return _is_bare_codestream(copy) or _verify_jxl_integrity(Path(copy))


_is_relative_to = _common._is_relative_to


_replace_suffix_token = _common._replace_suffix_token


def _apply_rename(name: str, rename_from: str, rename_to: str) -> str:
    """--rename-from/--rename-to on one output FILE name — same semantics as
    the transcoder's resolve_output_convert: literal, case-sensitive, first
    occurrence, stem only (the extension never changes). A missing token
    leaves the name as it is."""
    stem, ext = os.path.splitext(name)
    if rename_from and rename_from in stem:
        stem = stem.replace(rename_from, rename_to, 1)
    return stem + ext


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
_PATH_ABSENT, _PATH_PRESENT = _common.PATH_ABSENT, _common.PATH_PRESENT
_PATH_UNREADABLE = _common.PATH_UNREADABLE


_changed_since = _common._changed_since
_stat_identity = _common._stat_identity


# Why an in-place replacement was refused (process_group). Logged and kept as
# the file's error detail; the next run re-encodes the new version.
_CHANGED_IN_PLACE = ("the source changed while it was being re-encoded (another "
                     "program or run wrote it) — replacing it would overwrite "
                     "that newer version with a re-encode of the old one")
_ORIGIN_UNREAD_IN_PLACE = ("its marks could not be read: the re-encode carries no "
                           "jxlphoto-origin, which only this file can give it — "
                           "kept as it is (run again once ExifTool reads it)")
_MPG_UNREAD_IN_PLACE = ("group markers could not be read: not replaced (a page of a "
                        "multi-page document must not be replaced without its "
                        "siblings; run again once ExifTool reads them)")
# R3-S1 (2.31.1-dev11): a page of a group in the folder of a file whose marks
# could not be read, when its group cannot be proven complete.
_MPG_GROUP_UNPROVEN = ("its multi-page group could not be proven complete (a file in "
                       "its folder could not be read): not replaced (fail closed; run "
                       "again once ExifTool reads that file)")


def _discard_in_place_temp(it) -> None:
    """Remove the verified re-encode of an in-place item that will NOT replace
    its source. It sits in staging or beside the source under a .tmp name;
    the source itself is never touched here."""
    try:
        it["write"].unlink()
    except OSError:
        pass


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
# (A-098, _warn_unopenable_names): each said once. Cleared per run.
_UNOPENABLE_NAMES_SAID = set()
# Round 115: the JXLs this run checked that carry no integrity record
# (_codesum_problem "none", normcased): said once at the end
# (_log_codesum_none). Cleared per run.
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
_NOT_PERFECT_WHAT = "JXL"
_METADATA_UNEXPECTED_FILES = set()
_CODESUM_NONE = set()


def _record_planned_outputs(*a, **k): return _common._record_planned_outputs(_G, *a, **k)


def _output_changed_since_planned(*a, **k): return _common._output_changed_since_planned(_G, *a, **k)


def _swap_into_place(*a, **k): return _common._swap_into_place(_G, *a, **k)


def _flush_to_disk(*a, **k): return _common._flush_to_disk(_G, *a, **k)


# #1115: an in-place replacement is on the disk before the only copy goes, not
# only in the cache (#617's rule for the delete gates).
_NOT_FLUSHED_IN_PLACE = ("the re-encode could not be flushed to the disk before it replaced "
                         "the only copy — the original stays")


# --verify-roundtrip was typed for this run (set by _configure_run each run).
# The setting VERIFY_ROUNDTRIP alone checks only what deletes or replaces
# (_verify_wanted, the owner's decision #1).
_VERIFY_TYPED = False
# Whether ANY file of this run is checked (main(), after planning), for the
# memory budget; None = not decided by a run (a direct caller): the setting.
_VERIFY_IN_RUN = None


def _verify_wanted(in_place=False) -> bool:
    """Is the re-encode of a source decoded and compared with it before it
    replaces or deletes that source? --verify-roundtrip: every re-encode;
    VERIFY_ROUNDTRIP (the gate's switch): only in a run that deletes, or for a
    file replaced in place. Never for a derivative (not a copy)."""
    if DERIVATIVE:
        return False
    return bool(_VERIFY_TYPED or (VERIFY_ROUNDTRIP and (DELETE_SOURCE or in_place)))


# The (size, mtime_ns) of each output right after THIS run put it at its final
# path, keyed by source (#618, review 261110 item 4.2). The delete gate trusted
# "promoted this run" + integrity: an output another run replaced in between
# (a valid JXL of another photo) certified the deletion. A source this run
# never recorded (a direct caller, a test) is not checked. Cleared per run.
_promoted_identity = {}


def _note_promoted(src_str, final_path) -> None:
    try:
        st = os.stat(final_path)
    except OSError:
        _promoted_identity[src_str] = False
    else:
        _promoted_identity[src_str] = (st.st_size, st.st_mtime_ns)


def _changed_since_promoted(src_str, final_path):
    """Why the output at `final_path` is no longer the one this run wrote for
    `src_str`, or None."""
    rec = _promoted_identity.get(src_str)
    if rec is None:
        return None
    if rec is False:
        return "the output could not be read right after this run wrote it"
    try:
        st = os.stat(final_path)
    except OSError as e:
        return f"the output could not be checked ({e})"
    if (st.st_size, st.st_mtime_ns) != rec:
        return ("the output changed after this run wrote it (another run "
                "replaced it?)")
    return None


def _reset_abort(*a, **k): return _common._reset_abort(_G, *a, **k)


def _aborted(*a, **k): return _common._aborted(_G, *a, **k)


def _signal_abort(*a, **k): return _common._signal_abort(_G, *a, **k)
def _ctrl_c_finishes_the_run(*a, **k): return _common._ctrl_c_finishes_the_run(_G, *a, **k)
def _end_if_interrupted(*a, **k): return _common._end_if_interrupted(_G, *a, **k)
def _interrupted(*a, **k): return _common._interrupted(_G, *a, **k)
_as_completed = _common._as_completed
_future_result = _common._future_result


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


def _fmt_secs(s):
    """Seconds as "42s" or "7m46s" for the planning timings."""
    s = int(round(s))
    return f"{s // 60}m{s % 60:02d}s" if s >= 60 else f"{s}s"


def _fmt_eta(s):
    """A remaining-time estimate as "40s" or "6m": whole minutes above one,
    so an extrapolation from the rate so far does not look exact."""
    s = max(0, s)
    return f"{int(round(s))}s" if s < 60 else f"{int(round(s / 60))}m"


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


_marker_matches = _common._marker_matches



_marker_anchor_index = _common._marker_anchor_index

_validate_export_folder_name = _common._validate_export_folder_name


# ExifTool detection - try multiple name variants
_exiftool_cmd = None
def _get_exiftool_cmd(*a, **k): return _common._get_exiftool_cmd(_G, *a, **k)

# cjxl detection - early exit with a clear message if the encoder is missing
_cjxl_cmd = None
def _get_cjxl_cmd(*a, **k): return _common._get_cjxl_cmd(_G, *a, **k)

_tool_version = _common._tool_version
def _warn_if_version_unknown(*a, **k): return _common._warn_if_version_unknown(_G, *a, **k)
def _warn_if_temp_path_long(*a, **k): return _common._warn_if_temp_path_long(_G, *a, **k)

_tool_at_least = _common._tool_at_least
_keep_alpha_flags = _common._keep_alpha_flags


# ─────────────────────────────────────────────
# USER SETTINGS - GENERAL
# ─────────────────────────────────────────────

CJXL_DISTANCE = 1.0
# Target distance for the NEW files (0-25). This is the whole point of the
# tool: archives were written at high quality (d=0.05-0.1) and are recompressed
# smaller later when storage runs short.
# 0   = lossless re-encode (only useful from a LOSSLESS source, see below)
# 1.0 = "visually lossless" (~8MB from a 45MP/16-bit original) — typical target
# 2.0 = smaller still, still very good for screen viewing

CJXL_EFFORT = 7
# Compression effort (1-10). Controls file size and encode time, NOT quality.
# 7 is the sweet spot for camera photos.

CJXL_BUFFERING = None
# [libjxl >= 0.12 only] --buffering flag passed to cjxl. None = cjxl chooses:
# streaming, except at effort 7 with distance >= 3, effort 8-9 with distance
# > 0.5 and effort 10+ (whole image at once, 2.5-8x the RAM). 1 = always
# stream: at effort 7 ~1.5% larger files, same quality; at effort 8-9 the file
# effort 7 would give (cjxl 0.12, measured: docs/README_jxl_recompressor.md,
# "Streaming vs whole-image"). See WORKER_MEMORY_FRACTION.

CJXL_TIMEOUT = 900
# Per-file cjxl/djxl timeout in seconds.

EXIFTOOL_TIMEOUT = CJXL_TIMEOUT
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

WORKER_MEMORY_FRACTION = 1.0
# Caps the memory the parallel encodes may take. The peak of one cjxl is
# estimated from the largest image in the batch and the encode settings: cjxl
# encodes the whole image at once (2.5-8x the memory of its usual streaming
# encode) at effort 7 with distance >= 3, effort 8-9 with distance > 0.5,
# effort 10+, or --buffering 0. At most as many cjxl as fit run at once, and
# the memory left over pays for extra workers that decode and convert the
# next files meanwhile. The whole run stays within this fraction of the memory
# WORKER_MEMORY_LIMIT picks (by default the smaller of what the system can
# still commit and the physical RAM still available). 0 disables the cap.
# 1.0 by default (the TIFF encoder keeps 0.8): the per-cjxl estimate already
# sits ~10% above the measured peak, and every other step of a file is
# budgeted on its own.

WORKER_MEMORY_LIMIT = "both"
# What the --workers cap budgets from (WORKER_MEMORY_FRACTION of it):
# "both"     -> the smaller of the two below (default).
# "commit"   -> memory the system can still commit (RAM + pagefile). The hard
#               limit: past it cjxl fails (WinError 1455). Alone, with a large
#               pagefile, it can allow more workers than the RAM holds, and the
#               run then pages to disk.
# "physical" -> physical RAM still available (free + standby cache). Alone it
#               ignores the commit limit: with a small pagefile and programs
#               that reserve more than they use (browsers), cjxl can fail.
# On Linux both read MemAvailable.

TEMP_DIR = None
# Scratch dir for exiftool argfiles and --verify-roundtrip decodes.
# None = system temp.
# No '%' in its path (nor in the system temp's when None): ExifTool reads it
# as a format code, so a run with one stops before its first file (v2.31.0).

TEMP2_DIR = None
# Staging dir (fast SSD): outputs are written there and moved to the final
# destination per file. None = write directly at the destination.

VERIFY_STAGING_COPY = True
# A move out of staging to ANOTHER drive is a copy. True -> the copy is read
# back and compared with the staged file (size + MD5) before it takes the final
# name, in every run. False -> only in a run that deletes its sources (there
# the comparison always runs, whatever this says). One drive: a rename, never
# compared (nothing to compare). An in-place replacement out of staging is
# always compared (#572).

OVERWRITE = "smart"
# False      -> skip files whose output already exists
# "smart"    -> recompress only when the source JXL is newer than the output
# True       -> always recompress
# NOTE: in-place modes (8, and 0 without an output folder) never "skip" — the
# output IS the input, so their timestamps always tie. See _would_skip.

ON_DOWNGRADE = "ask"
# What to do when the requested d/e CANNOT gain anything over what the file
# already is (same distance as an already-lossy source, or a LOWER distance —
# quality cannot be recovered, the file only grows). One of:
# "ask"     -> batch prompt before the run (interactive only; unattended = skip)
# "copy"    -> copy the original JXL verbatim (zero generation loss)
# "skip"    -> leave it out of the run
# "convert" -> re-encode anyway (you were warned)

ON_REGENERATION = "ask"
# What to do when the source file is ALREADY a lossy re-encode (gen >= 2 in
# the encode record — an encoder output is born at gen=1, so a master's first
# recompression never fires it; see _regeneration_action) and the request
# would add ANOTHER lossy generation.
# Measured on real files: each extra lossy generation costs ~0.2-0.6 dB of
# PSNR on top of what the byte reduction alone costs (at a fixed file size,
# and growing with the number of generations), and the recorded nominal d
# stops describing the result — a 19-generation chain landed 9 dB below a
# single direct encode at the same file size. d_new > d_old cannot see this — it
# compares one step at a time; the generation count is what the history
# warns about. Same values as ON_DOWNGRADE, and independent of it: when both
# fire, the more conservative action wins (skip > copy > ask > convert).

ON_UNKNOWN = "convert"
# What to do with JXLs that carry NO encoding record (not written by this
# toolkit, or written with --encode-tag off), so nothing can be compared.
# Same values as ON_DOWNGRADE. Default converts: with nothing to compare
# against, the request is taken literally.

ON_SCAN = "copy"
# What to do when a FILM SCAN (below) would be re-encoded LOSSY — whatever its
# source distance. Same values as ON_DOWNGRADE. Default copies the file
# verbatim: a scan can only be redone by scanning again, and the heavy
# processing a raw negative gets later (inversion, curves) magnifies a loss
# that is invisible in the file. A lossless request, and derivatives
# (--output-icc, --resize-*, --sharpen), are never affected. Independent of
# the other policies: the more conservative action wins.

SCAN_SCOPE = "all"
# Which scans ON_SCAN protects: "all" (default) or "raw" — raw scans only
# (the encoder's jxlphoto-scan:raw; a scan with no such marker counts as raw).

SCANNER_SOFTWARE = (
    "SilverFast",
    "VueScan",
    "Epson Scan",
    "Nikon Scan",
    "FlexColor",
    "Frontier",
    "EZ Controller",
    "ScanGear",
    "Plustek",
)
# A JXL is a film scan when the encoder marked it (jxlphoto-scan:raw/final),
# when it is the IR page of a split scan (jxlphoto-subfiletype:4), when its
# Software tag CONTAINS one of these (case-insensitive), or when it was made
# from a TIFF (jxlphoto-origin:tiff8/tiff16) that had neither a Software tag
# nor camera EXIF (lab scans, Epson Scan) — the last three cover masters
# archived before the marker existed. Same list as the encoder's. Never one
# the encoder marked jxlphoto-scan:no (a camera TIFF that had lost its tags).

JBRD_POLICY = "copy"
# JXLs transcoded from JPEG carry a jbrd box — the ORIGINAL JPEG is bit-exact
# recoverable from them (djxl --reconstruct_jpeg), and checksums.md5 binds
# their bytes for the transcoder's delete gates. Recompressing destroys both.
# "copy"    -> copy verbatim (default: the archive keeps its JPEG recovery)
# "skip"    -> leave it out of the run
# "convert" -> re-encode anyway: the jbrd is lost and the JPEG is no longer
#              recoverable from the output. Logged per file.

KEEP_SMALLER = True
# After re-encoding, compare sizes: if the new JXL is NOT smaller than the
# source, replace it with a verbatim copy of the source (same bytes, zero
# generation loss). Protects photos that were already well compressed.
# In-place runs keep the original file instead (nothing changes).

EXPLORER_THUMBNAIL = "auto"
# A small sRGB JPEG of the image stored inside the output JXL, which jxl-thumb
# (https://github.com/rsilvabr/jxl-thumb, 0.2.0+) shows in Windows Explorer
# instead of decoding the photo. Also --explorer-thumbnail.
# "auto" (default) -> every output when jxl-thumb is installed for this
#          Windows user, lossless outputs (--distance 0) only otherwise: a
#          lossless JXL has no small preview inside, so a thumbnail otherwise
#          means decoding the whole file. Lossy files keep a 1:8 preview.
# "on"   -> every output. "off" -> none.
# A re-encode never inherits the source's (the metadata copy does not carry
# the box); a verbatim copy keeps it, still valid.
# --refresh-explorer-thumbnails writes, renews or (with "off") removes them in
# EXISTING JXLs in place, keeping each file's modified date (with "keep", a
# value of its own: leaves them, and only puts the EXIF where IrfanView reads it).
# Needs djxl and ImageMagick; without them the output is written without it.

EXPLORER_THUMBNAIL_SIZE = 768
# Long side in pixels. 768 is the largest thumbnail Explorer asks for its icon
# views (extra large icons); bigger requests (preview pane) use the JXL itself.

EXPLORER_THUMBNAIL_MAX_SHARE = 0.10
# Small files get none: an image no larger than EXPLORER_THUMBNAIL_SIZE, or a
# thumbnail that would be more than this share of the file (an 800 px d=3 JXL
# of 50 KB, a 2048 px derivative). Those decode fast anyway. A 45 MP master's
# thumbnail is 0.05-1% of it.

OUTPUT_ICC = None
# Colour-converted DERIVATIVE instead of a plain recompression. None = keep the
# source colour space (the normal recompressor). Otherwise one of:
#   "sRGB"      -> built-in sRGB (Pillow/LittleCMS)
#   "AdobeRGB"  -> built-in Adobe RGB (1998)-compatible matrix/TRC profile
#   <path>      -> any RGB .icc/.icm file
# The pixels are decoded at 16 bits, converted (relative colorimetric + black
# point compensation: in Python for plain matrix/shaper profiles, see
# FAST_COLOR_CONVERSION, else with ImageMagick) and re-encoded at
# CJXL_DISTANCE, still 16 bits. A derivative is a separate, disposable copy: it
# is never written in place, never deletes anything, and never proves that the
# original TIFF is archived (its jxlphoto-src/srcsum markers are removed).

FAST_COLOR_CONVERSION = True
# --output-icc only. True -> when the master's profile and the target are
# both plain matrix/shaper profiles (a 3x3 matrix with gamma or sRGB-form
# curves: Pillow's sRGB, AdobeRGB, ProPhoto and the other working spaces),
# the colour is converted in Python with littleCMS's own math and the image
# goes to cjxl in memory: no ImageMagick and no temporary PNG (up to 270 MB
# per 45 MP master in TEMP_DIR). Never more than 1 apart in 65535 from
# ImageMagick's result (measured on real masters). Any other profile, a
# resize or a sharpening keeps ImageMagick. False -> always ImageMagick (as
# up to v2.31.0-rc1).

REDERIVE_ON_ENCODE_CHANGE = True
# Derivatives only (--output-icc / --resize-* / --sharpen). Each derivative
# records its recipe AND the distance/effort it was encoded with
# (jxlphoto-derived:sRGB/d4e9). True -> a sync run re-derives an existing
# derivative whose recorded distance/effort differ from this run's, exactly as
# it already does when the colour/size/sharpening recipe changes.
# False -> only a recipe change re-derives; new distance/effort apply to new
# files only. Derivatives written before v2.7.0 record no distance/effort and
# are never re-derived for it (run once with --overwrite to refresh them).
# Can also be set via --rederive-on-encode-change / --no-rederive-on-encode-change.

REDERIVE_ON_LOWER_EFFORT = False
# Derivatives only, and only while REDERIVE_ON_ENCODE_CHANGE is True: what to
# do when this run asks for the SAME distance as the existing derivative but a
# LOWER effort. At one distance cjxl aims at the same quality; a higher effort
# only buys a smaller file. So:
# False -> keep the existing derivative (default): re-encoding it would cost
#          CPU time and return a larger file. A higher effort still re-derives.
# True  -> re-derive on any distance/effort change, in either direction.
# A distance change always re-derives (a lower distance is a larger, finer
# file: neither direction is "better").
# Streamed encodes carry an "s" in the record (sRGB/d3e9s). cjxl 0.12 streams
# below effort 7, at effort 7 under distance 3, at effort 8-9 up to distance
# 0.5, and always with --buffering 1-3; a streamed lossy effort 8-9 encode is
# effort 7's file (measured, see CJXL_BUFFERING). So e9s ranks as e7s, below a
# whole-image e7, and a whole-image e9 replaces it. Records without the "s"
# (whole image, or written before the mark existed) read as whole-image.
# Can also be set via --rederive-on-lower-effort / --no-rederive-on-lower-effort.

ENCODE_TAG_MODE = "history"
# The NEW encoding parameters are APPENDED to the chain (gen= reconciled at
# its head) in the output's xmpMM:History entry, mirroring jxl_tiff_encoder.py.
# This setting only decides where a VISIBLE copy goes:
# "history"  -> nowhere else (default)
# "comment"  -> also XMP exif:UserComment (Windows Explorer's "Comments")
# "title"    -> also XMP-dc:Description (Explorer's Title; before v2.24.0 the
#               only place; unrelated text is kept first)
# "software" -> also the EXIF Software field
# "xmp"      -> the old default's name: same as "history"
# "off"      -> record nothing (the History entry says "no encode record");
#               any previous record is STRIPPED, so a later run never trusts
#               stale parameters. The only way to deliberately discard the
#               lineage.
# A source written before v2.24.0 keeps its chain in dc:Description or
# Software: it is read there, and the output gets it in the History.

VERIFY_ROUNDTRIP = True
# The delete gate's switch, as in jxl_tiff_encoder.py (2.31.1-dev6, the owner's
# decision #1): True -> a run that DELETES its sources (--delete-source) or
# REPLACES them in place (mode 8, mode 0 without an output folder) decodes the
# source JXL and the output and compares the pixels before the delete/replace.
# A copy to another folder without a delete is not checked (as before), a
# derivative never (it is not a copy). --verify-roundtrip checks every
# re-encode of the run, whatever this says. Lossless->lossless requires
# pixel-identical decodes; anything involving a lossy step uses brightness +
# PSNR sanity floors below. Needs djxl, numpy and imagecodecs.
VERIFY_LOSSY_MIN_MEAN_RATIO = 0.7
VERIFY_LOSSY_MIN_PSNR = 20.0
# The lowest PSNR floor (dB). Since 2.31.1-dev23 (round 122, the owner's D-7)
# the new encode's distance raises it: 32 dB up to d=0.1, 25 up to 0.25, 22
# up to 0.5, 20 up to 1.0 (_LOSSY_PSNR_FLOORS in jxl_photo_common.py).

DELETE_SKIPPED = False
# Also delete sources whose output already existed (archive interrupted between
# conversion and unlink). The existing output must still pass every gate.

DELETE_SOURCE = False
# Delete each source JXL after its output is written, verified at its FINAL
# path, and (for verbatim copies) MD5-matched. Three confirmations unless the
# wrapper already charged them (--delete-confirm-off).

PROVENANCE_CHECK = "path"
# "path"    -> an existing output is matched to the source replacing it by the
#              recorded jxlphoto-src location id (free)
# "content" -> also accepts a matching jxlphoto-srcsum (survives moved folders)
# Every run refuses to OVERWRITE an existing output whose markers name a
# different origin (a markerless one is overwritten as before); with
# --delete-source in a collapsing mode every existing output must match.
# There is no "adopt" here: recompressor outputs keep the source JXL's own
# markers verbatim, so an archive made by jxl_tiff_encoder.py is provable as-is.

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

UNDATED_OTHER_SCENE = "refuse"
# Only in a run that deletes its sources, and only where no camera wrote
# the capture time of both the file and the output it would write over (film
# scans: no time, or one given to the whole roll). That output can be the only
# copy of an older photo, so it must be proven that the two are one photo:
# both were made from the same file, or they are the same picture.
# Likeness is no proof. Not proven, also a photo that was only edited since:
# "refuse"  - nothing is written, both files stay, the run ends with exit 1.
# "replace" - the older one is written over; the log names each (WARNING).
# Two different capture times are never replaced so. Per run:
# --undated-other-scene. Not taken from the settings overlay. Details:
# docs/behavior_and_limitations.md, "Another photo of the same name".

EXIFTOOL_IGNORE_MINOR = False
# What to do when exiftool refuses to write a recompressed JXL over an error
# it calls "minor" - in practice maker notes it cannot parse (the source's
# EXIF carries them, and every write to a file holding them is refused).
# False (default) - the file is an ERROR, its source stays as it is, and the
#   error names this setting.
# True - exiftool runs with -m: it writes anyway and carries the block it
#   could not read over AS IT IS, without checking it (said per file). Never
#   together with --delete-source nor in place (mode 8, mode 0 without an
#   output folder): that run exits 2.
# Per run: --exiftool-ignore-minor. Not taken from the settings overlay.

# ─────────────────────────────────────────────
# USER SETTINGS - MODES CONFIGURATION
# ─────────────────────────────────────────────

CONVERTED_JXL_FOLDER = "recompressed_jxl"
# Mode 1: subfolder created inside the input folder.

JXL_FOLDER_NAME = "JXL_recompressed"
# Modes 3 and 5: folder created inside/next to each source folder.

JXL_SUFFIX_TO_REPLACE = "JXL"
JXL_SUFFIX_REPLACE = "JXL_small"
# Mode 4: folder token replaced ("16B_JXL" -> "16B_JXL_small"); when the token
# is not found, "_JXL_small" is appended instead.

EXPORT_MARKER = "_EXPORT"
# Modes 6/7: only files under a folder whose name starts/ends with this marker.

EXPORT_JXL_FOLDER = "16B_JXL_small"
# Modes 6/7: output folder created under the marker folder.

EXPORT_JXL_SUBFOLDER = ""
# Mode 7 only: only files under EXPORT_MARKER/<this subfolder> are processed;
# the subfolder level is dropped from the output path. Empty = all subfolders.

# ─────────────────────────────────────────────
# SAFETY SETTINGS
# ─────────────────────────────────────────────

DELETE_CONFIRM = True
# Ask before deleting originals. The wrapper charges its own confirmations and
# passes --delete-confirm-off.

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
    "CJXL_DISTANCE": ("float", 0.0, 25.0),
    "CJXL_EFFORT": ("int", 1, 10),
    "CJXL_BUFFERING": ("choice", None, 0, 1, 2, 3),
    "CJXL_TIMEOUT": ("int", 1, None),
    "EXIFTOOL_TIMEOUT": ("int", 1, None),
    "EXIFTOOL_STAY_OPEN": ("bool",),
    "EXIFTOOL_BATCH_STALL": ("int", 1, None),
    "EXIFTOOL_BATCH_TIMEOUT": ("int", 1, None),
    "TEMP_DIR": ("path?",),
    "TEMP2_DIR": ("path?",),
    "VERIFY_STAGING_COPY": ("bool",),
    "WORKER_MEMORY_FRACTION": ("float", 0.0, 2.0),   # 0 = no cap; above 1 trusts the estimate
    "WORKER_MEMORY_LIMIT": ("choice", "both", "commit", "physical"),
    # ON_UNKNOWN, ON_REGENERATION, JBRD_POLICY and KEEP_SMALLER are safety
    # settings since 2.31.1-dev11 (the owner's decision #15): not here.
    "ON_DOWNGRADE": ("choice", "ask", "copy", "skip", "convert"),
    "ON_SCAN": ("choice", "ask", "copy", "skip", "convert"),
    "SCAN_SCOPE": ("choice", "all", "raw"),
    "SCANNER_SOFTWARE": ("strs",),
    "FAST_COLOR_CONVERSION": ("bool",),
    "EXPLORER_THUMBNAIL": ("choice", "auto", "on", "off"),
    "EXPLORER_THUMBNAIL_SIZE": ("int", 64, 2048),
    "EXPLORER_THUMBNAIL_MAX_SHARE": ("float", 0.0, 1.0),
    "REDERIVE_ON_ENCODE_CHANGE": ("bool",),
    "REDERIVE_ON_LOWER_EFFORT": ("bool",),
    "ENCODE_TAG_MODE": ("choice", "history", "comment", "title", "xmp", "software", "off"),
    "CONVERTED_JXL_FOLDER": ("name",),
    "JXL_FOLDER_NAME": ("name",),
    "JXL_SUFFIX_TO_REPLACE": ("name",),
    "JXL_SUFFIX_REPLACE": ("name",),
    "EXPORT_MARKER": ("name",),
    "EXPORT_JXL_FOLDER": ("name",),
    "EXPORT_JXL_SUBFOLDER": ("name?",),
}
# Settings computed from another one: they follow it (see _apply_settings_overlay).
_OVERLAY_DERIVED = {"EXIFTOOL_TIMEOUT": "CJXL_TIMEOUT"}
_SETTINGS_OVERLAY = _apply_settings_overlay(globals(), "jxl_recompressor", _OVERLAY_SETTINGS,
                                            _OVERLAY_DERIVED)

SCRIPT_DIR = Path(__file__).parent
# JXLPHOTO_LOG_DIR (environment variable) moves the log folders elsewhere —
# the test suite and the real-photo battery set it so their runs never
# land in Logs\ next to the scripts.
LOG_DIR = (Path(os.environ["JXLPHOTO_LOG_DIR"]) if os.environ.get("JXLPHOTO_LOG_DIR")
           else SCRIPT_DIR / "Logs") / "jxl_recompressor"

counter_lock = threading.Lock()
_counter = {"done": 0, "total": 0}
# What the deletion actually did. Module-level because process_group owns the
# delete gate but main() owns the summary.
_delete_stats = {"deleted": 0, "deleted_archived": 0, "kept": 0}

# Per-file failure reason recorded by convert_one, so the run summary can say
# WHAT failed instead of a bare "error" (the reason used to exist only in the
# per-file log line, and the summary's failures list carried the status word).
_error_details = {}
# What the end-of-run list says for a verified re-encode that could not be put
# in place (the REPLACE FAILED lines above it carry the exact error).
_REPLACE_FAILED_DETAIL = ("REPLACE FAILED: the verified re-encode could not be put in "
                          "place and the original is kept (the cause is in the "
                          "REPLACE FAILED line above)")

# Lower-cased fragments of the errors a run out of memory produces (Windows
# commit limit, Python, cjxl, exiftool's Perl). Only used for the end-of-run
# hint. "memoryerror" matches because an empty exception message is recorded
# as its type name (see convert_one / process_group).
_MEMORY_ERROR_SIGNATURES = ("winerror 1455", "memoryerror", "bad_alloc",
                            "cannot allocate memory", "out of memory",
                            "jxlencoderprocessoutput failed",
                            "failed to create image frame",
                            "getting pixel data failed")

# A-163: cjxl says "Getting pixel data failed" for any bad input; with one of
# these words the error is the FILE's (truncated, unreadable), not memory.
_NOT_MEMORY_WORDS = ("truncated", "input file")

# --output-icc runtime state, reset at the top of main() (the test suite runs
# several main()s in one process).
_OUTPUT_ICC_LABEL = None     # "sRGB" / "AdobeRGB" / "icc-<md5>"
_OUTPUT_ICC_BYTES = None
_OUTPUT_ICC_PATH = None      # the profile written once to a temp file for magick
_SRGB_ICC_PATH = None        # assigned to sources that decode without any profile (A3)
_FORCE_REDERIVE = set()      # final paths whose derived marker names another target
# Sources whose verbatim copy replaced an existing output (not in place): the
# summary counts them as overwrites too — "ovw" is "an existing output was
# replaced", whether by a re-encode or by a copy. Run state, reset in main().
_COPIED_OVER_EXISTING = set()
# What this run goes on to write over without asking for a proof (_find_other_photos'
# `unasked`), for the line at its end (_common._over_unproven). Run state.
_OVER_UNASKED = {}
# What it skips although the JXL there does not say that it was made of the same photo:
# the counts (_common._settle_skips). Run state.
_SKIPS = {}

# --output-icc: how this run's colour conversions were done, for the line at
# the end of the run (D8 of plan 261120 srgb-fast). Reset at the top of main().
_COLOUR_ROUTES = {"python": 0, "magick": 0}
_COLOUR_ROUTES_LOCK = threading.Lock()


def _count_colour_route(route: str) -> None:
    with _COLOUR_ROUTES_LOCK:
        _COLOUR_ROUTES[route] += 1


# --output-icc: the Python colour conversion's tables, built once per run and
# per source profile and shared by every worker (plan 261120 srgb-fast: built
# per file, 24 workers' copies did not fit in the CPU cache and the run got
# slower). None = that profile keeps ImageMagick. Reset at the top of main().
_COLOUR_TRANSFORMS = {}
_COLOUR_TRANSFORMS_LOCK = threading.Lock()


def _colour_transform(src_icc: bytes):
    """The run's shared _matrix_shaper_transform from src_icc to the
    --output-icc profile, or None (built once, under the lock)."""
    with _COLOUR_TRANSFORMS_LOCK:
        if src_icc not in _COLOUR_TRANSFORMS:
            _COLOUR_TRANSFORMS[src_icc] = _matrix_shaper_transform(src_icc, _OUTPUT_ICC_BYTES)
        return _COLOUR_TRANSFORMS[src_icc]

# --resize-*/--sharpen runtime state, reset at the top of main() like the
# --output-icc trio above (the test suite runs several main()s in one process).
RESIZE_MODE = None           # "long" / "short" / "percent" / None
RESIZE_VALUE = None
ALLOW_UPSCALE = False
SHARPEN = "none"             # none / screen / print
SHARPEN_SIGMA = None         # expert overrides (deliberately OUTSIDE the label)
SHARPEN_GAIN = None
SHARPEN_THRESHOLD = None

DERIVATIVE = False           # --output-icc OR resize OR sharpen
_DERIVED_LABEL = None        # jxlphoto-derived:<recipe> for this run

# Script defaults for every global the CLI mutates, captured at import. main()
# resets run-scoped state UNCONDITIONALLY at entry (a second in-process run used
# to inherit the first one's armed --delete-source / --overwrite / --staging —
# the same class as the encoder's #431), and the reset must restore THESE values
# and not hardcoded literals: a user who edits a setting in the file must not
# have it silently revert at the top of every run. New parameters go last.
_LINKS = None               # the links of this run, in modes 6 and 7 (_common._RunLinks)
_RUN_DEFAULTS = {
    "_LINKS": None,
    "OVERWRITE": OVERWRITE,
    "EXIFTOOL_IGNORE_MINOR": EXIFTOOL_IGNORE_MINOR,
    "DELETE_SOURCE": DELETE_SOURCE,
    "DELETE_CONFIRM": DELETE_CONFIRM,
    "DELETE_SKIPPED": DELETE_SKIPPED,
    "VERIFY_ROUNDTRIP": VERIFY_ROUNDTRIP,
    "KEEP_SMALLER": KEEP_SMALLER,
    "REDERIVE_ON_ENCODE_CHANGE": REDERIVE_ON_ENCODE_CHANGE,
    "ON_DOWNGRADE": ON_DOWNGRADE,
    "ON_REGENERATION": ON_REGENERATION,
    "ON_UNKNOWN": ON_UNKNOWN,
    "ON_SCAN": ON_SCAN,
    "SCAN_SCOPE": SCAN_SCOPE,
    "SCANNER_SOFTWARE": SCANNER_SOFTWARE,
    "JBRD_POLICY": JBRD_POLICY,
    "ENCODE_TAG_MODE": ENCODE_TAG_MODE,
    "CJXL_DISTANCE": CJXL_DISTANCE,
    "CJXL_EFFORT": CJXL_EFFORT,
    "CJXL_BUFFERING": CJXL_BUFFERING,
    "PROVENANCE_CHECK": PROVENANCE_CHECK,
    "OVERWRITE_GUARD": OVERWRITE_GUARD,
    "UNDATED_OTHER_SCENE": UNDATED_OTHER_SCENE,
    "TEMP2_DIR": TEMP2_DIR,
    "REDERIVE_ON_LOWER_EFFORT": REDERIVE_ON_LOWER_EFFORT,
    # --output-icc only assigns it when the flag is given: without the reset a
    # second in-process run without the flag inherited the first one's target
    # and wrote a colour-converted DERIVATIVE (#529).
    "OUTPUT_ICC": OUTPUT_ICC,
    "EXPLORER_THUMBNAIL": EXPLORER_THUMBNAIL,
    # Assigned only when their flag is given: a second in-process run without
    # them kept the first one's marker and folders (refactor plan 261113, B-1).
    "EXPORT_MARKER": EXPORT_MARKER,
    "EXPORT_JXL_SUBFOLDER": EXPORT_JXL_SUBFOLDER,
    "EXPORT_JXL_FOLDER": EXPORT_JXL_FOLDER,
}

# XMP dc:Relation provenance markers — the same strings the encoder writes, so
# a recompressed archive stays provable by the DECODER's delete gates.
SRC_PREFIX = "jxlphoto-src:"
SRCSUM_PREFIX = "jxlphoto-srcsum:"
ORIGIN_PREFIX = _common.ORIGIN_PREFIX
# dc:Relation token: the EXIF Orientation (2-8) of the JPEG a JXL was made
# from. A JXL made from a rotated JPEG keeps the pixels as the JPEG stored
# them plus an orientation in its CODESTREAM; a re-encode turns the pixels
# upright and its codestream says 1, so the original value is recorded here,
# once, and carried forward. The transcoder reads it to give a JPEG its
# original orientation back. Never in a jbrd container or a verbatim copy.
ORIENTATION_PREFIX = "jxlphoto-orientation:"
# Film scan marker written by the encoder: jxlphoto-scan:raw / :final.
SCAN_PREFIX = "jxlphoto-scan:"
SUBFILETYPE_PREFIX = "jxlphoto-subfiletype:"
# The encoder's THUMB_XMP_FLAG: this JXL is the THUMBNAIL page of a split TIFF
# (a reduced-resolution preview). A derivative run makes none of it.
THUMB_FLAG = "jxlphoto-thumb"
PAGE_PREFIX = _common.PAGE_PREFIX
_CAMERA_THUMB_MAX_SIDE = _common._CAMERA_THUMB_MAX_SIDE


_magick_out_path = _common._magick_out_path


_is_camera_thumbnail_page = _common._is_camera_thumbnail_page
_is_mask_page = _common._is_mask_page


# dc:Relation token naming what the FIRST master of this photo was made from:
# tiff8 / tiff16 (encoder), jpeg / png8 / png16 / png (transcoder, pixel
# re-encode), jpeg (recompressor re-encoding a jbrd JXL), jxl-lossy /
# jxl-lossless (recompressor, a JXL no toolkit script wrote, as jxlinfo reads
# its header; plain `jxl` when jxlinfo could not tell, and in files written by
# v2.10.0). Written once by the script that first touches a clean input, then
# carried forward unchanged — absent means unknown, never guessed. The only
# reader is the recompressor's --on-regeneration guard (_hidden_generations).
_TOOLKIT_MARKER_NAMESPACE = _common._TOOLKIT_MARKER_NAMESPACE
# An encode record anywhere in Description/Software: the input came from this
# toolkit (an older version, before the origin marker existed).
_ORIGIN_RECORD_RE = re.compile(r"(?:^|\|)\s*cjxl d=", re.MULTILINE)
# Multi-page group id, written by the encoder into every page's dc:Relation.
# Pages that share a document live or die together: the delete gate removes
# the whole group or nothing (a half-deleted group is spread across two
# folders with a dangling master page).
MULTIPAGE_XMP_MARKER = "jxlphoto-mpg:"
MULTIPAGE_PAGES_PREFIX = "jxlphoto-pages:"
# The encoder's PAGES_XMP_PREFIX: how many JXLs the split produced. The delete
# gate keeps a group whose pages are not all in the run (#574).

DERIVED_XMP_PREFIX = "jxlphoto-derived:"
# dc:Relation token on every --output-icc output: "<prefix><label>", label =
# sRGB / AdobeRGB / icc-<md5[:12]>. Marks the file as a colour-converted
# derivative (NOT an archive of the original) and records its target, so a
# run with a different target re-derives instead of trusting the old file.
ICC_PROFILE_PREFIX = _common.ICC_PROFILE_PREFIX
# The encoder's: the ORIGINAL ICC profile, byte for byte, as
# "jxlphoto-iccprofile:<base64>" in dc:Relation. Files written up to v2.18.x
# carry it in XMP CreatorTool as "ICC:<base64>"; both are read (_carried_icc),
# and an output written from such a file moves it to the token
# (_legacy_icc_lines). A --output-icc derivative carries the TARGET profile.
ICC_INHERITED_XMP_FLAG = "jxlphoto-icc:inherited"
EXIF_INHERITED_XMP_FLAG = _common.EXIF_INHERITED_FLAG
# Written by the encoder on pages that inherit IFD0's ICC. Meaningless on a
# derivative (it carries its own converted profile) — removed there.

# The encoder's encoding-parameters tag: "cjxl d=0.1 e=7", possibly several in
# a " | "-separated chain (the LAST one is the current file's).
_ENCODE_TAG_RE = _common._ENCODE_TAG_RE

_GEN_TAG_RE = _common._GEN_TAG_RE

_MACHINE_BLOCK_RE = _common._MACHINE_BLOCK_RE

_MIN_EFFECTIVE_DISTANCE = _common._MIN_EFFECTIVE_DISTANCE
_MIN_EFFECTIVE_DISTANCE_PRE_012 = _common._MIN_EFFECTIVE_DISTANCE_PRE_012


_min_effective_distance = _common._min_effective_distance
_known_distance_floor = _common._known_distance_floor
_effective_distance = _common._effective_distance


def _warn_distance_clamp(*a, **k): return _common._warn_distance_clamp(_G, *a, **k)


def _cjxl_buffering_flag():
    """--buffering flag for cjxl >= 0.12; empty list otherwise (flag doesn't exist there).

    Probes _get_cjxl_cmd() because THIS script has a configurable cjxl path and
    must version-check the binary it will actually run. jxl_jpeg_transcoder.py's
    copy probes the bare "cjxl" for the same reason — that is where its calls
    go. The two are deliberately not identical and are not in SHARED_HELPERS.
    """
    if CJXL_BUFFERING is not None and _tool_at_least(_get_cjxl_cmd() or "cjxl", 0, 12):
        return [f"--buffering={CJXL_BUFFERING}"]
    return []


_STREAMING_BYTES_PER_PIXEL = _common._STREAMING_BYTES_PER_PIXEL
_WHOLE_IMAGE_E7_BYTES_PER_PIXEL = _common._WHOLE_IMAGE_E7_BYTES_PER_PIXEL
_WHOLE_IMAGE_E8_BYTES_PER_PIXEL = _common._WHOLE_IMAGE_E8_BYTES_PER_PIXEL
_MODULAR_LOSSY_BYTES_PER_PIXEL = _common._MODULAR_LOSSY_BYTES_PER_PIXEL
_UNKNOWN_IMAGE_PIXELS = 60_000_000

# Peak private memory, in bytes per pixel, of the steps a recompressor worker
# runs on a file besides the full-size cjxl: djxl to a 16-bit PNG (19 measured)
# and the magick recipe (36 with Lab + unsharp + resize), plan
# 261004_Claude_plan_memoria-workers.md, +~10% margin. One budget covers any
# of them: a worker runs one at a time.
_SIDE_STEP_BYTES_PER_PIXEL = 40

# Bytes per pixel of the PNG a derivative hands to cjxl — the Python colour
# conversion's (FAST_COLOR_CONVERSION) and, since v2.31.0, ImageMagick's,
# which was conv.png on disk: it stays in memory while its worker waits for a
# cjxl slot and while cjxl reads it. 16-bit RGBA = 8.
_FAST_PNG_BYTES_PER_PIXEL = 8


def _fast_colour_possible() -> bool:
    """Can a file of this run take the Python colour conversion? (The run's
    flags only; each file still passes _fast_colour_png's own checks.)"""
    return bool(FAST_COLOR_CONVERSION and OUTPUT_ICC and not RESIZE_MODE
                and SHARPEN == "none")

# How many full-size cjxl encodes may run at once (_run_cjxl_full); None = no
# limit. Set by main() from _memory_capped_pipeline for the length of the
# pool, then cleared.
_CJXL_SLOTS_N = None
_CJXL_SEMAPHORE = None


def _set_cjxl_slots(n):
    """Limit the full-size cjxl encodes to `n` at a time (None/0 = no limit)."""
    global _CJXL_SLOTS_N, _CJXL_SEMAPHORE
    _CJXL_SLOTS_N = n or None
    _CJXL_SEMAPHORE = threading.BoundedSemaphore(n) if n else None


def _run_cjxl_full(cmd, input=None):
    """_run_captured for a full-size cjxl encode, holding one of the cjxl slots
    while it runs (see _memory_capped_pipeline). The wait happens before the
    process starts, so CJXL_TIMEOUT never counts it. `input`: bytes for cjxl's
    stdin (the Python colour conversion's PNG), else None."""
    extra = {} if input is None else {"input": input}
    sem = _CJXL_SEMAPHORE
    if sem is None:
        return _run_captured(cmd, CJXL_TIMEOUT, **extra)
    sem.acquire()
    try:
        return _run_captured(cmd, CJXL_TIMEOUT, **extra)
    finally:
        sem.release()


_cjxl_whole_image = _common._cjxl_whole_image


_cjxl_bytes_per_pixel = _common._cjxl_bytes_per_pixel
_cjxl_threads_for = _common._cjxl_threads_for
# --num_threads of the run's full-size encodes: set by main() with the cjxl
# slots for the length of the pool (_cjxl_threads_for), None otherwise.
_CJXL_THREADS = None
def _cjxl_threads_flag(*a, **k): return _common._cjxl_threads_flag(_G, *a, **k)
def _cjxl_threads_while(*a, **k): return _common._cjxl_threads_while(_G, *a, **k)


_windows_memory_status = _common._windows_memory_status


_linux_mem_available = _common._linux_mem_available


_available_commit_bytes = _common._available_commit_bytes


_available_physical_bytes = _common._available_physical_bytes


_MEMORY_LIMITS = ("both", "commit", "physical")
# How the cap's log and warning name the budget it used.
_MEMORY_BUDGET_TEXT = {"commit": "the system can still commit (RAM + pagefile)",
                       "physical": "of physical RAM still available"}


def _available_memory_bytes(*a, **k): return _common._available_memory_bytes(_G, *a, **k)


def _memory_capped_workers(*a, **k): return _common._memory_capped_workers(_G, *a, **k)


def _largest_encode_pixels(items):
    """The largest image cjxl will ENCODE this run, or None when the source
    size is the answer: only a resized derivative encodes fewer pixels than
    it decodes. An item whose dimensions are unknown counts at its full size
    (fail closed: a smaller estimate could oversubscribe the memory)."""
    if not (DERIVATIVE and RESIZE_MODE):
        return None
    largest = 0
    for it in items:
        w, h = it.get("dims") or (0, 0)
        if not (w and h):
            return None
        geom = _resize_geometry(w, h, RESIZE_MODE, RESIZE_VALUE, ALLOW_UPSCALE)
        largest = max(largest, geom[0] * geom[1] if geom else w * h)
    return largest or None


def _memory_capped_pipeline(requested, max_pixels, distance, effort,
                            buffering=None, cjxl_pixels=None):
    """(workers, cjxl_slots) for the recompressor's pool.

    The peak that matters is cjxl's; the other steps of a file (djxl, the
    magick recipe, exiftool, the checks) need a fraction of it. So at most
    `cjxl_slots` full-size encodes run at once (_run_cjxl_full) and the memory
    left over goes to extra workers that decode and convert the next files
    meanwhile — a slot no longer sits idle while its worker is busy with the
    other steps. Worst case = every slot at its cjxl peak plus every extra
    worker at its side-step peak, within WORKER_MEMORY_FRACTION of the budget
    (_available_memory_bytes). cjxl_slots is None when nothing is capped
    (fraction 0, memory unknown).

    `cjxl_pixels` is the largest image cjxl will really ENCODE when that is
    smaller than the source (a resized derivative: a 2048 px copy of a 45 MP
    master is ~3 MP); the side steps still decode the full `max_pixels`.
    A derivative run (DERIVATIVE, or one that converts colour in Python,
    _fast_colour_possible) adds the PNG it holds in memory while it waits for
    its slot (_FAST_PNG_BYTES_PER_PIXEL) to the cjxl budget: ImageMagick's
    PNG is in memory too since v2.31.0.
    """
    if WORKER_MEMORY_FRACTION <= 0:
        return requested, None
    if WORKER_MEMORY_LIMIT not in _MEMORY_LIMITS:
        logger.warning(f"WORKER_MEMORY_LIMIT = {WORKER_MEMORY_LIMIT!r} is not one of "
                       f"{', '.join(_MEMORY_LIMITS)} — using 'both'")
    pixels = max_pixels if max_pixels > 0 else _UNKNOWN_IMAGE_PIXELS
    enc_pixels = (min(cjxl_pixels, pixels) if cjxl_pixels and cjxl_pixels > 0
                  else pixels)
    per_cjxl = enc_pixels * _cjxl_bytes_per_pixel(distance, effort, buffering)
    if DERIVATIVE or _fast_colour_possible():
        per_cjxl += enc_pixels * _FAST_PNG_BYTES_PER_PIXEL
    per_side = pixels * _SIDE_STEP_BYTES_PER_PIXEL
    avail, budget = _available_memory_bytes()
    if avail is None:
        logger.info("Memory: could not read the available memory — "
                    "--workers not capped")
        return requested, None
    total = avail * WORKER_MEMORY_FRACTION
    slots = max(1, int(total // max(per_cjxl, per_side)))
    extra = 0
    _verifying = VERIFY_ROUNDTRIP if _VERIFY_IN_RUN is None else _VERIFY_IN_RUN
    if per_cjxl > per_side and not _verifying:
        # --verify-roundtrip decodes both images inside Python (not measured):
        # no extra workers then, exactly the pre-pipeline cap.
        extra = max(0, min(slots, int((total - slots * per_cjxl) // per_side)))
    workers = min(requested, slots + extra)
    slots = min(slots, workers)
    if _cjxl_whole_image(distance, effort, buffering):
        kind = "whole-image"
    else:
        kind = "streaming"
    logger.info(f"Memory: ~{per_cjxl / 2**30:.1f} GB per cjxl ({kind} encode, "
                f"{enc_pixels / 1e6:.0f} MP, d={distance} e={effort}), "
                f"~{per_side / 2**30:.1f} GB per file being prepared | "
                f"{avail / 2**30:.1f} GB available ({budget}) | "
                f"workers {workers}, cjxl at a time {slots}")
    if workers < requested:
        hint = ""
        if kind == "whole-image" and effort >= 8:
            hint = (" This distance/effort makes cjxl encode the whole image at "
                    "once. --buffering 1 would stream it, but a streamed effort "
                    "8+ encode is effort 7's file (~8% larger): for a light run "
                    "use effort 7 instead.")
        elif kind == "whole-image":
            hint = (" This distance/effort makes cjxl encode the whole image at "
                    "once; --buffering 1 keeps it streaming (~3x less memory, "
                    "files ~1.5% larger, same quality).")
        more = (f"; {workers - slots} more worker(s) decode and convert the next "
                f"files meanwhile" if workers > slots else "")
        logger.warning(f"--workers {requested} reduced to {workers}: {slots} cjxl "
                       f"process(es) at ~{per_cjxl / 2**30:.1f} GB each fit in the "
                       f"{avail / 2**30:.1f} GB {_MEMORY_BUDGET_TEXT[budget]} "
                       f"(WORKER_MEMORY_FRACTION={WORKER_MEMORY_FRACTION}, "
                       f"WORKER_MEMORY_LIMIT={WORKER_MEMORY_LIMIT}){more}.{hint}")
    return workers, slots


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


# The second name an in-place group swap gives each original while the group
# is replaced (_swap_group_in_place, rc8): <page name>.<8 hex>.jxlphoto-swap.
_SWAP_LEFTOVER_RE = re.compile(r"^(?P<page>.+)\.[0-9a-f]{8}\.jxlphoto-swap$")


def _sweep_swap_leftovers(finals) -> None:
    """The second names a killed in-place group swap left beside these outputs
    (the review of rc8's fixes, M1). One that is the same file as its page (the
    run died before the page was replaced) is removed; one that is another file
    — the original of a page that was replaced — is named at WARNING and never
    touched: the document may be in two generations, and only the user can
    tell which pages to put back."""
    folders = {Path(str(f)).parent for f in finals
               if f is not None and not _common._through_link(_G, f)}
    for folder in folders:
        try:
            entries = list(os.scandir(folder))
        except OSError:
            continue
        for e in entries:
            m = _SWAP_LEFTOVER_RE.match(e.name)
            if not m:
                continue
            try:
                if not e.is_file(follow_symlinks=False):
                    continue
            except OSError:
                continue
            page = Path(folder) / m.group("page")
            # Round 122 (U-31): the page's state decides a delete -- never
            # "missing" for a page that cannot be looked at.
            _page_state = _path_state(page)
            try:
                same = (_page_state == _PATH_PRESENT
                        and os.path.samefile(e.path, str(page)))
            except OSError:
                same = False
            if same:
                try:
                    os.unlink(e.path)
                    logger.info(f"Removed {e.name}: a second name of {page.name} left by "
                                f"an interrupted in-place recompression")
                except OSError as exc:
                    logger.warning(f"Could not remove {e.path}, a second name of "
                                   f"{page.name} ({exc})")
            elif _page_state == _PATH_UNREADABLE:
                logger.warning(f"{e.path} was left by an interrupted in-place "
                               f"recompression and {page.name} cannot be looked at: "
                               f"both kept, check them")
            elif _page_state == _PATH_PRESENT:
                logger.warning(f"{e.path} is the original of {page.name}, kept by an "
                               f"in-place recompression that was interrupted: "
                               f"{page.name} is its re-encode. If the pages of that "
                               f"document are now in two generations, rename this file "
                               f"back over {page.name}; otherwise delete it")
            else:
                logger.warning(f"{e.path} is the original of {page.name}, kept by an "
                               f"in-place recompression that was interrupted, and "
                               f"{page.name} is missing: rename this file back to "
                               f"{page.name}")


def _abort_on_duplicate_outputs(*a, **k): return _common._abort_on_duplicate_outputs(_G, *a, **k)


def _abort_on_output_over_a_source(items, why=None) -> None:
    """A-010: exit 2, before anything is written, when an item that writes
    (not in place) has as its destination ANOTHER source of this same run —
    one the policy may have told to skip (--on-unknown skip). Mode 2 with the
    output folder inside the input tree took `16B_JXL\\from_lightroom\\x.jxl`
    as a source (SKIP (policy)) and overwrote it with the re-encode of
    `16B_JXL\\x.jxl` in the same run. Every source counts, whatever its action;
    the duplicate abort only ever saw the writing items.

    `why` ({normcase(source): reason}, from _drop_own_outputs_from_sources):
    why such a source could not be proven to be this run's own output; each
    ERROR line says it (2.31.1-dev11)."""
    sources = {}
    for it in items:
        sources.setdefault(os.path.normcase(str(it["src"])), it["src"])
    hits = []
    for it in items:
        if not _action_writes(it.get("action")) or it.get("in_place"):
            continue
        key = os.path.normcase(str(it["final"]))
        if key in sources and key != os.path.normcase(str(it["src"])):
            hits.append((it["src"], sources[key]))
    if not hits:
        return
    why = why or {}
    # The files that could not be proven first, each with its reason: with
    # one of them no file of the output folder is taken out of the sources
    # (_drop_own_outputs_from_sources, all or nothing), so the pairs below
    # may all be proven ones — the cause is these.
    for key in sorted(why)[:10]:
        logger.error(f"Not proven to be the output of one of this run's sources: "
                     f"{sources.get(key, key)} ({why[key]})")
    if len(why) > 10:
        logger.error(f"... and {len(why) - 10} more not proven")
    for src, other in hits[:10]:
        reason = why.get(os.path.normcase(str(other)))
        logger.error(f"Output would overwrite another source of this run: {src} -> {other}"
                     + (f" ({reason})" if reason else ""))
    if len(hits) > 10:
        logger.error(f"... and {len(hits) - 10} more")
    logger.error("Aborting: an output path is another file this run takes as a source "
                 "(the output folder is inside the input tree?). Nothing was written. "
                 "Pick an output folder outside the input, or one named "
                 + ", ".join(_own_output_folder_names_shown())
                 + " (the scan leaves those out), or another mode.")
    sys.exit(2)


def _lineage_chain(info) -> list:
    """The encode record of one _read_encode_params_batch entry as a list of
    (d, e) — numbers where they convert, the text otherwise."""
    entries, _stored = _merge_lineage_blocks(info.get("desc") or "",
                                             info.get("software") or "",
                                             info.get("history") or "")
    chain = []
    for d, e in entries:
        try:
            chain.append((float(d), int(e)))
        except (TypeError, ValueError):
            chain.append((d, e))
    return chain


def _own_output_proof(out_info, src_info):
    """None when the file at an item's destination (`out_info`, its
    _read_encode_params_batch entry) is PROVEN to be that item's own output
    (`src_info`: the item's source), else the reason it is not (2.31.1-dev11,
    the owner's decision of 30/11). Pure. Proven only when all hold:
      1. both were read;
      2. the same source marks (_markers_match under PROVENANCE_CHECK) — a
         file without marks (a jbrd, another program's JXL) never passes;
      3. the source's encode record is not empty and is a PREFIX of the
         destination's, which is either longer (one encode more of the same
         chain: what a re-encode of this item writes) or equal with the same
         jxlphoto-srcsum on both (the verbatim copy keep-smaller or the
         "copy" policy leave)."""
    if (not out_info or not src_info or out_info.get("unread", True)
            or src_info.get("unread", True)):
        return "its marks could not be read"
    if not _markers_match(out_info, src_info, PROVENANCE_CHECK):
        return "it carries no marks naming the same source"
    mine, there = _lineage_chain(src_info), _lineage_chain(out_info)
    if mine and there[:len(mine)] == mine and (
            len(there) > len(mine)
            or (src_info.get("srcsum") and src_info.get("srcsum") == out_info.get("srcsum"))):
        return None
    return "its encode record is not this file's record plus a later encode"


def _drop_own_outputs_from_sources(items):
    """(items, unproven): the sources of this run that are PROVEN to be the
    output of another of its items (_own_output_proof) are taken out.

    Mode 2 with an output folder of free name INSIDE the input (`<lib>
    "<lib>\\small copies" --mode 2`): from the second run on, every output of
    the first is found as a source, and every master names it as its
    destination — A-010's refusal then ended every run with exit 2. A pair
    (A writes onto B's path, A not in place) is read once, in ONE batch, only
    when there is one (no pair: no read at all). B is proven only when every
    pair onto it is, and unproven[normcase(B)] says why it is not.

    ALL OR NOTHING (the review of R8a): one file that cannot be proven and
    NO file leaves the sources — the run is then judged exactly as before
    this exception, on the same list (A-010's abort, which names the file
    and the reason). Taking out only the proven ones left the unproven file
    as an ordinary source of the run whenever its own master did not write
    (a policy skip, marks that could not be read): A-010's abort, which only
    looks at items that write, no longer ended the run, and that file — an
    earlier generation, another master's copy — was re-encoded IN PLACE
    under --delete-confirm-off, where the run used to exit 2."""
    by_src = {os.path.normcase(str(it["src"])): it for it in items}
    pairs = []
    for a in items:
        if a.get("in_place"):
            continue
        b = by_src.get(os.path.normcase(str(a["final"])))
        if b is None or b is a:
            continue
        pairs.append((a, b))
    if not pairs:
        return items, {}
    wanted = {}
    for a, b in pairs:
        for p in (a["src"], b["src"]):
            wanted.setdefault(str(p), p)
    info = _read_encode_params_batch(list(wanted.values()))
    unproven = {}
    targets = {}
    for a, b in pairs:
        key = os.path.normcase(str(b["src"]))
        targets[key] = b
        reason = _own_output_proof(info.get(str(b["src"])), info.get(str(a["src"])))
        if reason is not None and key not in unproven:
            unproven[key] = reason
    if unproven:
        logger.warning(f"{len(unproven)} of the {len(targets)} file(s) in the output folder "
                       f"that this run's sources would write could not be proven to be "
                       f"their own outputs: none is taken out of the sources (all or "
                       f"nothing)")
        return items, unproven
    drop = {id(b) for b in targets.values()}
    if drop:
        logger.info(f"{len(drop)} file(s) in the output folder are outputs of this run's own "
                    f"sources (same source marks, a later encode of the same record): not "
                    f"taken as sources")
    return [it for it in items if id(it) not in drop], unproven

def setup_logger(*a, **k): return _common.setup_logger(_G, *a, **k)


_utf8_console = _common._utf8_console


# Machine-readable run summary for the jxl_photo.py wrapper.
#
# A manifest run spawns one child PER ENTRY, each writing its own log file, so
# the wrapper had no way to total a multi-entry run: the user saw only the last
# entry's "Done:" line and had to open N logs to find out whether anything
# failed. The wrapper consumes this line and does NOT print it.
#
# Gated behind --summary-json so a direct human run never sees the JSON. Keep
# the key names stable: jxl_photo.py parses them.
SUMMARY_PREFIX = _common.SUMMARY_PREFIX

# A pathological run (unreadable drive) could fail every file; the line still
# has to fit in a pipe buffer, so the list is capped and the wrapper is told.
SUMMARY_MAX_FAILURES = 200


def _log_failure_recap(*a, **k): return _common._log_failure_recap(_G, *a, **k)


def emit_summary_json(enabled: bool, *, ok: int, overwritten: int, skipped: int,
                      errors: int, log_file, extras: Optional[Dict[str, int]] = None,
                      failures: Optional[list] = None, dry_run: bool = False,
                      unreadable: Optional[list] = None) -> None:
    """Print one JSON line the wrapper can aggregate. No-op without the flag.

    `extras` is a plain label -> count map (e.g. {"Thumbnails excluded": 758}),
    so the wrapper can sum and render script-specific stats without knowing
    what they mean. `failures` is a list of (file, reason) pairs. `dry_run`
    marks counts as "would have" so the wrapper can label the block instead of
    reporting a simulation as finished work. Without the flag the failed files
    are named once more at the end of the log (_log_failure_recap). The
    JXLs without an integrity record are counted either way
    (_log_codesum_none, round 115).
    """
    _log_codesum_none()
    _log_metadata_summary()
    # Round 126: the list of every source that is not a perfect output
    # (the block at the end without --summary-json, the files in the
    # destination folders, the `not_perfect` key).
    _np = _finish_not_perfect(failures or (), unreadable or (), dry_run=dry_run,
                              summary=enabled)
    if not enabled:
        _log_failure_recap(failures)
        _common._links_end(_G)
        return
    _links = _common._links_end(_G)
    failures = failures or []
    unreadable = unreadable or []
    payload = {
        "script": Path(__file__).stem,
        "ok": ok,
        "overwritten": overwritten,
        "skipped": skipped,
        "errors": errors,
        "unreadable": len(unreadable),
        "dry_run": dry_run,
        **_metadata_summary_keys(),
        "extras": {k: v for k, v in {**(extras or {}), **_common._links_counts(_G)}.items() if v},
        "failures": [{"file": f, "reason": r} for f, r in failures[:SUMMARY_MAX_FAILURES]],
        "failures_truncated": len(failures) > SUMMARY_MAX_FAILURES,
        "unreadable_files": [{"file": f, "reason": r} for f, r in unreadable[:SUMMARY_MAX_FAILURES]],
        **_np,
        **_links,
        "log": str(log_file),
    }
    try:
        # Straight to stdout, not through the logger: the timestamp prefix and
        # the log file copy would both be noise, and the wrapper matches on the
        # line starting with the prefix.
        print(SUMMARY_PREFIX + json.dumps(payload, ensure_ascii=False), flush=True)
    except Exception:
        pass  # a summary line must never take down a finished run


_rejected_log_lock = threading.Lock()


def _log_rejected_file(*a, **k): return _common._log_rejected_file(_G, *a, **k)


def next_count(*a, **k): return _common.next_count(_G, *a, **k)


def confirm_deletion_jxl(is_lossy: bool) -> bool:
    """Interactive confirmation before deleting/replacing source JXLs.
    Lossy: type the current time (HHMM) shown on screen. Lossless: type 'yes'.
    Returns True if confirmed, False if cancelled."""
    from datetime import datetime as _dt
    print()
    print()
    print()
    if is_lossy:
        print("  [!] WARNING -- source JXLs will be DESTROYED")
        print(f"     Recompressing LOSSY (distance={CJXL_DISTANCE}) -- the original")
        print("     JXL cannot be recovered from the smaller one. This is IRREVERSIBLE.")
        now   = _dt.now()
        token = now.strftime("%H%M")
        print(f"     Current time: {now.strftime('%H:%M')}  ->  to confirm, type: {token}")
        print()
        try:
            answer = input("     > ").strip()
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if answer == token:
            print("     Confirmed. Source JXLs will be deleted/replaced after verification.")
            print()
            return True
        else:
            print("     Cancelled. No files will be deleted.")
            print()
            return False
    else:
        print("  [!] WARNING -- source JXLs will be DESTROYED")
        print("     Source JXLs will be deleted/replaced after the new file is verified.")
        print("     Type 'yes' to confirm, anything else to cancel.")
        print()
        try:
            answer = input("     > ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if answer == "yes":
            print("     Confirmed. Source JXLs will be deleted/replaced after verification.")
            print()
            return True
        else:
            print("     Cancelled. No files will be deleted.")
            print()
            return False


# ---------------------------------------------------------------------------
# JXL box / hash utilities
# ---------------------------------------------------------------------------

has_jbrd_box = _common.has_jbrd_box


_jbrd_box_state = _common._jbrd_box_state


md5_of_file = _common.md5_of_file


# ---------------------------------------------------------------------------
# Provenance (which source made an output). Same markers as the encoder's —
# the recompressor copies them verbatim, so they still point at the ORIGINAL
# source (the TIFF), which is exactly what the decoder's delete gates compare.
# ---------------------------------------------------------------------------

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


def _drop_derivative_inputs(files):
    """`files` minus the JXLs that carry a jxlphoto-derived marker — modes 6/7
    without an explicit subfolder (the 261103 review of delivery A, S1/S2). A
    derivative next to its master shares the master's name and lands on the
    same output, whatever its folder is called: even a name only the run that
    made it knew (--export-jxl-folder 16B_JXL_sRGB), which the folder skip
    (_skip_other_tool_output) cannot know. A file whose marker cannot be read
    is kept: the duplicate-output check still guards it."""
    if not files:
        return files
    labels = _read_derived_markers_batch(list(files))
    kept = [f for f in files if not labels.get(str(f))]
    _n = len(files) - len(kept)
    if _n:
        logger.info(f"Ignored {_n} derivative JXL(s) below the export marker (they carry a jxlphoto-derived marker: copies made from a master, not masters) — to process them, run mode 7 with --export-subfolder set to their folder")
    return kept


def _read_derived_markers_batch(*a, **k): return _common._read_derived_markers_batch(_G, *a, **k)


def _markers_match(out_info: dict, src_info: dict, mode_check: str = "path") -> bool:
    """Does the existing output record the SAME origin as the source JXL in
    front of it?

    Both sides carry the encoder's jxlphoto-src/srcsum pair pointing at the
    ORIGINAL source (the TIFF), so equality means "same photo": the recompressor
    copies them verbatim, and an earlier recompress of this same source stamped
    the same ids.

    mode_check mirrors the other scripts' --provenance: "path" requires the
    recorded LOCATION (jxlphoto-src) to agree — the strict, documented default —
    while "content" ALSO accepts a matching source-BYTES id (jxlphoto-srcsum),
    which survives a moved folder. The flag used to be assigned and never read,
    so path runs quietly accepted content-only matches.

    "content" is a SUPERSET of "path", exactly like _provenance_ok in the other
    scripts and like the help says ("also accepts"): it used to compare the
    srcsum ONLY, so a master re-exported in place (same path, new bytes) was
    refused with content and accepted with path.
    """
    if (out_info.get("src") and src_info.get("src")
            and out_info["src"] == src_info["src"]):
        return True
    if mode_check == "content":
        return bool(out_info.get("srcsum") and src_info.get("srcsum")
                    and out_info["srcsum"] == src_info["srcsum"])
    return False


def _markers_prove_archive(out_info: dict, src_info: dict,
                           mode_check: str = "path") -> bool:
    """The DELETE-side proof for a SKIPPED source: `_markers_match` (the
    overwrite guard's question, where the recorded location is enough) AND the
    same recorded source-bytes id on both sides.

    A master re-encoded from a CHANGED TIFF keeps the TIFF's path but carries
    a new srcsum. If it lands with an older date than the existing output
    (a restored backup), smart sync skips it, and the path alone let the
    output of the OLD master delete the new one. An output or a source
    without a srcsum proves nothing: fail closed.
    """
    if not _markers_match(out_info, src_info, mode_check):
        return False
    return bool(out_info.get("srcsum") and src_info.get("srcsum")
                and out_info["srcsum"] == src_info["srcsum"])


_argfile_safe = _common._argfile_safe


_struct_escape = _common._struct_escape


_history_mime = _common._history_mime


def _history_args(*a, **k): return _common._history_args(_G, *a, **k)


def _guard_refusal_hint(*a, **k): return _common._guard_refusal_hint(_G, *a, **k)


# Charset directives for exiftool argfiles:
# - FileName=UTF8: file paths in the argfile are UTF-8 (Windows default is the
#   system codepage, so non-ASCII paths would not be found).
# - UTF8: tag VALUES read/written are UTF-8, so non-ASCII metadata round-trips.
_ARGFILE_CHARSET = "-charset\nFileName=UTF8\n-charset\nUTF8\n"
# Does this exiftool report a status per command? {exiftool command: bool},
# asked once (_exiftool_batch_ok): what EXIFTOOL_STAY_OPEN needs.
_EXIFTOOL_BATCH = {}
# The kept-open ExifTool processes of this script (EXIFTOOL_STAY_OPEN).
_EXIFTOOL_POOL = _common._ExiftoolPool()


# Captured at import: some tests replace this module's `subprocess` with a stub.
_DEVNULL = subprocess.DEVNULL
_CompletedProcess = subprocess.CompletedProcess


_LONG_PATH_THRESHOLD = _common._LONG_PATH_THRESHOLD


_long_codec_paths = _common._long_codec_paths


_ansi_encodable = _common._ansi_encodable


def _argfile_via_stdin(*a, **k): return _common._argfile_via_stdin(_G, *a, **k)


# The PNG ImageMagick hands to the next step is a temp file, read once and
# deleted: zlib on 45 MP of 16-bit pixels cost ~6.5 s per photo, single-
# threaded (measured 2026-11-05: 9.0 s -> 2.4 s, same pixels in the JXL).
_TEMP_PNG_ARGS = ["-define", "png:compression-level=0",
                  # #635: without it ImageMagick writes an sRGB chunk INSTEAD of
                  # the iCCP when the profile is a standard sRGB one, and the
                  # "kept its ICC profile" check below refused the derivative.
                  "-define", "png:preserve-iCCP=true"]


def _run_captured(*a, **k): return _common._run_captured(_G, *a, **k)


def _run_to_memory(*a, **k): return _common._run_to_memory(_G, *a, **k)


_stderr_tail = _common._stderr_tail


def _timeout_detail(exc) -> str:
    """'<tool> timed out after <N>s': the tool and the limit that actually
    fired. Every timeout used to read "codec timed out after CJXL_TIMEOUT" —
    the twelve 120 s exiftool timeouts of the 2026-10-06 run were reported as
    900 s codec timeouts."""
    cmd = exc.cmd if isinstance(exc.cmd, (list, tuple)) else [exc.cmd]
    tool = Path(str(cmd[0])).stem if cmd and cmd[0] else "subprocess"
    return f"{tool} timed out after {exc.timeout:g}s"


def _exiftool_source(*a, **k): return _common._exiftool_source(_G, *a, **k)


def _xmp_block_args(*a, **k): return _common._xmp_block_args(_G, *a, **k)


def _run_exiftool_argfile(*a, **k): return _common._run_exiftool_argfile(_G, *a, **k)


def _exiftool_batch(*a, **k): return _common._exiftool_batch(_G, *a, **k)


_RELATION_BATCH_HEAD = _common._RELATION_BATCH_HEAD


# ---------------------------------------------------------------------------
# Encoding-parameter record: read the "cjxl d=X e=Y" tag the encoder stamps,
# classify the requested recompression against it, and restamp after encoding.
# ---------------------------------------------------------------------------

_NO_RECORD_SEGMENT = _common._NO_RECORD_SEGMENT


_history_record = _common._history_record


_strip_encode_params = _common._strip_encode_params


_reconcile_gen = _common._reconcile_gen


_append_encode_entry = _common._append_encode_entry
_fixed_distance = _common._fixed_distance


_merge_lineage_blocks = _common._merge_lineage_blocks


# Files per exiftool call when reading the encode records. 100 rather than
# 400: on a hard disk a batch takes ~20-30 s, so the planning progress line
# moves; each extra exiftool start costs ~0.14 s (~3.5 s over 3 327 files).
_ENCODE_RECORD_BATCH = 100


def _read_encode_params_batch(paths: list) -> dict:
    """{path str: {'desc': str, 'software': str, 'params': (d,e)|None,
    'gen': int, 'pixels': int, 'origin': str|None}} with one exiftool call per
    _ENCODE_RECORD_BATCH files — per-file spawns were minutes on a library.
    A slow read reports its progress (paced like the directory scan).

    `gen` is the reconciled generation count (max of the stored gen= token
    and the lossy chain length), read from the field that carries the record.
    A file exiftool gave no answer for — its batch failed, stalled, or
    returned no entry for it — comes back `unread: True` (#563: "cannot
    tell" is not "no record"): main() leaves it as it is and counts it as an
    error (#690). Before, it read as a file with no record ('unknown', the
    ON_UNKNOWN policy, convert by default), and a lossless film scan was
    re-encoded lossy in place past every guard (Fable's sweep, 2026-11-22).
    'pixels' is width*height (0 = unknown), read in the same exiftool call for the worker memory cap.
    'src' / 'srcsum' are the jxlphoto-src / jxlphoto-srcsum marks of the same
    dc:Relation (None when absent; 2.31.1-dev11, _own_output_proof).
    """
    info = {str(p): {"desc": "", "software": "", "history": "", "comment": "",
                     "params": None, "gen": 0,
                     "pixels": 0, "width": 0, "height": 0, "origin": None,
                     "scan": None, "thumb": False, "src": None, "srcsum": None,
                     "unread": True}
            for p in paths}
    index = {os.path.normcase(str(p)): str(p) for p in paths}
    # Quiet while it is fast (a warm cache); then a line per batch, at the
    # directory scan's growing gap, so a 3 327-file plan is not a wall of lines.
    _t0 = time.monotonic()
    pace = {"next": _t0 + _SCAN_QUIET_SECONDS, "gap": _SCAN_REPORT_EVERY, "done": 0}

    def on_no_output(chunk, r):
        logger.warning(f"Encode-tag read failed for a batch of "
                       f"{len(chunk)} file(s) (rc={r.returncode}) — "
                       f"they are left as they are (cannot tell what they hold)")

    def on_data(chunk, r, data):
        for entry in data:
            src = entry.get("SourceFile")
            # An Error entry — also an XMP ExifTool could not parse (R2,
            # A-090) — is no answer: the file stays unread (#690).
            if src is None or entry.get("Error"):
                continue
            key = os.path.normcase(str(Path(src)))
            if key not in index:
                continue
            desc = str(entry.get("Description") or "")
            software = str(entry.get("Software") or "")
            # The record can be SPLIT across the two fields (an older
            # version moved it, or left a shadow copy). Read the UNION:
            # the current parameters are the last entry of the merged
            # chain, and the generation count reconciles over BOTH —
            # counting one side alone undercounts in exactly the
            # damaging direction.
            # Since v2.24.0 the record lives in the History entry
            # (_history_record); older files keep it in the two fields.
            history = _history_record(entry.get("HistoryParameters"))
            comment = str(entry.get("UserComment") or "")
            merged_entries, merged_stored = _merge_lineage_blocks(
                desc, software, history)
            params = None
            if merged_entries:
                d, e = merged_entries[-1]
                try:
                    params = (float(d), int(e))
                except (TypeError, ValueError):
                    params = None
            counted = 0
            for d, _e in merged_entries:
                try:
                    if float(d) > 0:
                        counted += 1
                except ValueError:
                    continue
            gen = max(merged_stored, counted) if (merged_entries
                                                  or merged_stored) else 0
            try:
                width = int(entry.get("ImageWidth") or 0)
                height = int(entry.get("ImageHeight") or 0)
            except (TypeError, ValueError):
                width = height = 0
            pixels = width * height
            # jxlphoto-origin (ORIGIN_PREFIX): what the first master came
            # from, for the --on-regeneration guard (_hidden_generations).
            rel = entry.get("Relation")
            rel_values = [] if rel is None else (
                rel if isinstance(rel, list) else [rel])
            origin = None
            for t in rel_values:
                t = str(t).strip()
                if t.startswith(ORIGIN_PREFIX) and len(t) > len(ORIGIN_PREFIX):
                    origin = t[len(ORIGIN_PREFIX):]
                    break
            # The source marks, from the same dc:Relation (2.31.1-dev11, the
            # owner's decision of 30/11): _drop_own_outputs_from_sources
            # proves with them that a file in the output folder is the
            # output of this run's own source. Read like
            # _read_source_markers_batch reads them; None when absent.
            marks = {"src": None, "srcsum": None}
            for t in rel_values:
                t = str(t).strip()
                if t.startswith(SRC_PREFIX):
                    marks["src"] = t[len(SRC_PREFIX):]
                elif t.startswith(SRCSUM_PREFIX):
                    marks["srcsum"] = t[len(SRCSUM_PREFIX):]
            # A-037 (the owner's decision #24): a lossy JXL the transcoder
            # wrote before 2.31.1-dev10 carries no encode record — "lossy,
            # distance unknown", one generation the chain never saw
            # (_hidden_generations).
            unrecorded = int(not merged_entries and not merged_stored
                             and _transcoder_unrecorded(
                                 rel_values, entry.get("HistoryParameters")))
            info[index[key]] = {"desc": desc, "software": software,
                                "history": history, "comment": comment,
                                "params": params, "gen": gen,
                                "unrecorded": unrecorded,
                                "pixels": pixels, "width": width,
                                "height": height, "origin": origin,
                                "scan": _scan_kind_of(
                                    rel_values, software,
                                    camera=any(entry.get(k) is not None for k in
                                               ("ExposureTime", "FNumber",
                                                "FocalLength"))),
                                "thumb": (any(str(t).strip() == THUMB_FLAG
                                              for t in rel_values)
                                          or _is_camera_thumbnail_page(
                                              rel_values, width, height)),
                                "mask": _is_mask_page(rel_values),
                                "src": marks["src"], "srcsum": marks["srcsum"],
                                "unread": False}

    def on_error(chunk, e):
        logger.warning(f"Encode-tag batch failed ({e}); {len(chunk)} file(s) "
                       f"left as they are (cannot tell what they hold)")

    def on_done(chunk):
        pace["done"] += len(chunk)
        _done = pace["done"]
        _now = time.monotonic()
        if _done < len(paths) and _now >= pace["next"]:
            # Remaining time at the rate so far (the jbrd walk and the
            # output checks after it are seconds: see "Planned in").
            _eta = (_now - _t0) / _done * (len(paths) - _done)
            logger.info(f"  Encode records: {_done}/{len(paths)} read "
                        f"({_fmt_secs(_now - _t0)}, ~{_fmt_eta(_eta)} left)")
            pace["gap"] = min(pace["gap"] * _SCAN_REPORT_FACTOR, _SCAN_REPORT_MAX)
            pace["next"] = _now + pace["gap"]

    _exiftool_batch(paths, ("-j", "-s", "-s", "-s", "-XMP-dc:Description", "-Software",
                            "-XMP-xmpMM:HistoryParameters", "-XMP-exif:UserComment",
                            "-XMP-dc:Relation", "-ExposureTime", "-FNumber", "-FocalLength",
                            "-ImageWidth", "-ImageHeight",
                            "-charset", "FileName=UTF8", "-charset", "UTF8"),
                    "Encode records", on_data, on_no_output=on_no_output, on_error=on_error,
                    on_done=on_done, batch=_ENCODE_RECORD_BATCH, progress=False)
    return info


def _classify(src_params, new_d: float, new_e: int, gen: int = 0,
              floor: float = _MIN_EFFECTIVE_DISTANCE):
    """(category, reason) for recompressing a file whose recorded parameters
    are `src_params` ((d, e) or None) to the requested (new_d, new_e).

    `gen` is the reconciled generation count: it matters when the LAST chain
    entry is a lossless d=0 pass — the file LOOKS lossless but already
    carries lossy generations, and calling this "the FIRST lossy generation"
    would misdescribe exactly the case --on-regeneration guards.

    Categories:
      "ok"        — the request makes sense (smaller target, or first lossy
                    generation from a lossless source)
      "downgrade" — it cannot gain anything: same distance as an already-lossy
                    source, or a LOWER distance (quality cannot be recovered)
      "unknown"   — the file carries no encoding record
    """
    if src_params is None:
        return ("unknown", "no cjxl d=/e= record found (not written by this "
                           "toolkit, or written with --encode-tag off)")
    d_old, e_old = src_params
    if d_old == 0:
        if new_d == 0:
            if new_e > e_old:
                return ("ok", f"lossless source; effort {e_old}->{new_e} "
                              f"shrinks the file with zero quality loss")
            return ("downgrade", f"source is lossless (d=0 e={e_old}) and the "
                                 f"request is also lossless with effort {new_e} <= {e_old}: "
                                 f"same pixels, no size gain to buy")
        if gen >= 1:
            return ("ok", f"the last recorded pass was lossless (d=0), but the "
                          f"file already carries {gen} lossy generation(s) "
                          f"(gen={gen}): this is ANOTHER one at d={new_d}, not "
                          f"the first")
        return ("ok", f"source is lossless (d=0): this is the FIRST lossy "
                      f"generation, best possible quality at d={new_d}")
    # Compare EFFECTIVE distances: cjxl clamps every lossy distance at or
    # below _MIN_EFFECTIVE_DISTANCE to the same output (that is what the
    # warning says), so d=0.02 and d=0.05 are the same quality on disk.
    # Comparing nominals classified a --distance 0.05 request over a d=0.02
    # source as "ok" and paid a lossy generation for byte-identical quality.
    # d=0 (lossless) is not clamped and stays 0.
    # `floor` is the INSTALLED cjxl's (0.05 from libjxl 0.12, 0.01 before).
    # The record does not say which cjxl wrote the source, so an old d=0.02
    # file is compared as if this cjxl had written it: under 0.12 that reads
    # as "same distance" and the policy copies — the conservative side.
    d_old_eff = max(d_old, floor) if d_old > 0 else 0.0
    new_d_eff = max(new_d, floor) if new_d > 0 else 0.0
    if new_d_eff > d_old_eff:
        return ("ok", f"smaller target: d={d_old} -> d={new_d} "
                      f"(one generation of lossy re-encode)")
    if new_d_eff == d_old_eff:
        clamp_note = ""
        if 0 < d_old < floor or 0 < new_d < floor:
            clamp_note = (f" (cjxl clamps lossy distances below "
                          f"{floor} to the same output)")
        if new_e < e_old:
            return ("downgrade", f"same distance d={d_old} with LOWER effort "
                                 f"{new_e} < {e_old}: bigger file, same quality, "
                                 f"plus a generation of loss{clamp_note}")
        return ("downgrade", f"same distance d={d_old}: re-encoding buys nothing "
                             f"but a generation of loss (effort {e_old}->{new_e} "
                             f"only changes compute time here){clamp_note}")
    return ("downgrade", f"source is already lossy at d={d_old}; d={new_d} is a "
                         f"HIGHER quality it cannot recover — the file only grows")


def _policy_action(category: str, jbrd: bool) -> str:
    """Resolve the configured policies to an action: convert/copy/skip/ask."""
    if jbrd and JBRD_POLICY != "convert":
        return JBRD_POLICY
    if category == "ok":
        return "convert"
    if category == "downgrade":
        return ON_DOWNGRADE
    return ON_UNKNOWN


_ACTION_RANK = {"convert": 0, "ask": 1, "copy": 2, "skip": 3}


def _policy_flags_for(jbrd, category, regen, scan_act) -> tuple:
    """The options, each 'convert', that let a file the policies hold
    through (round 125): every guard that holds it, in the order the
    classification asks them -- the jbrd policy first, then the
    classification's own (--on-downgrade, or --on-unknown: a JPEG archive
    carries no encode record, so it holds one too when ON_UNKNOWN is not
    'convert'), the regeneration guard, the film-scan guard. Pure but for
    the policy settings it reads."""
    flags = []
    if jbrd and JBRD_POLICY != "convert":
        flags.append("--jbrd-policy convert")
    if category == "downgrade" and ON_DOWNGRADE != "convert":
        flags.append("--on-downgrade convert")
    elif category not in ("ok", "downgrade") and ON_UNKNOWN != "convert":
        flags.append("--on-unknown convert")
    if regen is not None and regen != "convert":
        flags.append("--on-regeneration convert")
    if scan_act is not None and scan_act != "convert":
        flags.append("--on-scan convert")
    return tuple(flags)


# What each option of _policy_flags_for says about the file it lets through.
_POLICY_FLAG_WHY = {
    "--jbrd-policy convert": "a lossless JPEG archive (jbrd box)",
    "--on-downgrade convert": "already at this distance or a finer one",
    "--on-unknown convert": "no encode record",
    "--on-regeneration convert": "at its regeneration limit",
    "--on-scan convert": "a film scan",
}


def _no_derivative_advice(skipped) -> list:
    """The lines after "N file(s) got NO derivative" (round 125): the
    skipped items grouped by the options that would write them, each group
    with its reason and its count; a file no option lets through (its
    multi-page group held, an interactive 'skip') says so. Pure."""
    groups = {}
    for it in skipped:
        groups.setdefault(tuple(it.get("policy_flags") or ()), []).append(it)
    lines = []
    for flags, members in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        if flags:
            why = ", ".join(_POLICY_FLAG_WHY.get(f, f) for f in flags)
            lines.append(f"  {len(members)} file(s): {why} -- pass {' '.join(flags)} "
                         f"to write them")
        else:
            lines.append(f"  {len(members)} file(s): held for another reason (a multi-page "
                         f"group held together, or a 'skip' answered): see their SKIP lines")
    return lines


def _more_conservative(a: str, b: str) -> str:
    """The safer of two policy actions: skip > copy > ask > convert."""
    return a if _ACTION_RANK[a] >= _ACTION_RANK[b] else b


# Origins whose first master already came out of a lossy step the gen= chain
# never saw: a JPEG, a JXL from another program that jxlinfo read as lossy,
# or one whose kind was not recorded (plain `jxl`, v2.10.0 — unknown is
# treated as lossy, the side that only asks). Each counts as ONE hidden
# generation for the --on-regeneration guard; the stored gen= never changes.
_ORIGINS_WITH_HIDDEN_LOSS = ("jpeg", "jxl", "jxl-lossy")


def _hidden_generations(origin, unrecorded: int = 0) -> int:
    """1 when `origin` (the jxlphoto-origin value, or None) names a lossy step
    before the first encode this toolkit recorded, else 0. tiff8/tiff16 and
    png8/png16/png are lossless sources; None or an unknown value adds
    nothing (the guard then behaves exactly as before v2.11).

    `unrecorded` (A-037, the owner's decision #24): the lossy encodes the
    file went through that no record names — a JXL the transcoder wrote
    before 2.31.1-dev10 (_transcoder_unrecorded) is one, at an unknown
    distance. Added on top of the origin's."""
    return (1 if origin in _ORIGINS_WITH_HIDDEN_LOSS else 0) + int(unrecorded or 0)


# The History entry of a JPEG/PNG -> JXL conversion of the transcoder
# ("jxl_jpeg_transcoder: from image/jpeg to image/jxl"): the parameters
# _history_args writes, the script's name first.
_TRANSCODER_ENCODE_ENTRY_RE = re.compile(
    r"\s*jxl_jpeg_transcoder:\s*from\s+image/(?:jpeg|png)\s+to\s+image/jxl\b")


def _transcoder_unrecorded(relation_values, history_parameters) -> bool:
    """True for a JXL the transcoder's lossy convert wrote before
    2.31.1-dev10 (A-037): it carries the transcoder's jxlphoto-src and a
    History entry of the transcoder, and the caller found no encode record in
    any field. A lossless archive (jbrd) carries no XMP at all, so it never
    matches. Pure."""
    if not any(str(t).strip().startswith(SRC_PREFIX) for t in relation_values or ()):
        return False
    items = ([] if history_parameters is None else
             history_parameters if isinstance(history_parameters, list)
             else [history_parameters])
    return any(_TRANSCODER_ENCODE_ENTRY_RE.match(str(h)) for h in items)


def _regeneration_action(gen: int, new_d: float, origin=None, unrecorded: int = 0):
    """ON_REGENERATION when this request would add a REPEATED lossy generation
    to a file that has already been lossy-recompressed at least once; None
    when the guard does not apply.

    The threshold is gen >= 2, not >= 1: every lossy file the toolkit's own
    encoder produces is born at gen=1, so guarding at 1 turned the
    recompressor's MAIN use case — taking the encoder's d=0.1 preview to the
    final d=1.0 — into an "ask" that silently skipped everything on
    headless runs. The first recompression of an encoder output is a normal,
    expected operation; the guard exists for the SECOND lossy re-encode
    onwards, where each pass adds ~0.2-0.6 dB of loss on top of what the
    byte reduction alone costs (measured at a fixed file size).

    A lossless request (new_d == 0) adds no generation — the d=0 entry is
    appended to the chain but costs no quality, so the guard stays quiet and
    --on-downgrade keeps covering the lossless-on-lossless cases.

    `origin` is the source's jxlphoto-origin value: a JPEG or lossy third-party
    origin is one generation the chain never recorded (_hidden_generations), so
    a gen=1 file made from one already counts as two.
    """
    if gen + _hidden_generations(origin, unrecorded) >= 2 and new_d > 0:
        return ON_REGENERATION
    return None


def _scan_kind_of(relation_values, software: str, camera: bool = True):
    """"raw"/"final" for a JXL of a film scan, "unknown" for one recognised
    only by its IR page, its Software tag, or as a TIFF master with neither a
    Software tag nor camera EXIF (archived before the encoder wrote
    jxlphoto-scan), None otherwise — pure. `camera`: the file carries an
    exposure, aperture or focal length. "jxlphoto-scan:no" is the encoder's
    verdict on a TIFF without either tag that it took for a camera TIFF (its
    160x120 thumbnail page): not a scan."""
    tokens = [str(t).strip() for t in relation_values or ()]
    for t in tokens:
        if t.startswith(SCAN_PREFIX) and len(t) > len(SCAN_PREFIX):
            _v = t[len(SCAN_PREFIX):]
            return None if _v == "no" else _v
    for t in tokens:
        if t.startswith(SUBFILETYPE_PREFIX):
            try:
                if int(t[len(SUBFILETYPE_PREFIX):]) & 4:
                    return "unknown"
            except ValueError:
                pass
    sw = str(software or "").casefold()
    if any(str(n).casefold() in sw for n in SCANNER_SOFTWARE if str(n).strip()):
        return "unknown"
    # The encode record can sit in Software (--encode-tag software): only
    # the text around it says what wrote the TIFF.
    _plain = re.sub(r"(?:^|\|)\s*(?:gen=\d+|cjxl\s+d=" + _common._DISTANCE_NUM
                    + r"\s+e=\d+)\s*(?=\||$)", "", sw)
    from_tiff = any(t.startswith(ORIGIN_PREFIX + "tiff") for t in tokens)
    if from_tiff and not _plain.strip(" |") and not camera:
        return "unknown"
    return None


def _scan_action(scan_kind, new_d: float):
    """ON_SCAN when this request would re-encode a film scan LOSSY; None when
    the guard does not apply (not a scan, a lossless request, a derivative,
    or a final scan under SCAN_SCOPE "raw"). An unmarked scan counts as raw:
    the side that keeps the file."""
    if scan_kind is None or new_d <= 0 or DERIVATIVE:
        return None
    if str(SCAN_SCOPE).lower() == "raw" and scan_kind == "final":
        return None
    return ON_SCAN


_gen_divergence_logged = False


def _log_gen_notes_once(*a, **k): return _common._log_gen_notes_once(_G, *a, **k)


def _encode_tag_mode(*a, **k): return _common._encode_tag_mode(_G, *a, **k)


def _visible_record_args(*a, **k): return _common._visible_record_args(_G, *a, **k)


def _record_field_value(*a, **k): return _common._record_field_value(_G, *a, **k)


def _next_record(desc: str, software: str, history: str = "",
                 unrecorded: int = 0) -> str:
    """The output's encode record: the source's chain (the union of its
    dc:Description, Software and History records) with this run's
    "cjxl d= e=" appended and gen= reconciled.

    `unrecorded`: lossy encodes no record names (A-037: a lossy JXL of the
    transcoder written before 2.31.1-dev10). They are generations all the
    same: gen= starts above them, never at 1."""
    merged_entries, merged_stored = _merge_lineage_blocks(desc, software, history)
    if unrecorded:
        _lossy = 0
        for _d, _e in merged_entries:
            try:
                _lossy += float(_d) > 0
            except ValueError:
                pass
        try:
            _new = float(CJXL_DISTANCE) > 0
        except (TypeError, ValueError):
            _new = False
        merged_stored = max(merged_stored, int(unrecorded) + _lossy + int(_new))
    merged_chain = " | ".join(
        ([f"gen={merged_stored}"] if merged_stored else [])
        + [f"cjxl d={_fixed_distance(d)} e={e}" for d, e in merged_entries])
    # Round 125: the distance cjxl really encodes at (a lossy one below its
    # floor is the floor), never the one asked for.
    record, stored, counted, _o = _append_encode_entry(
        merged_chain, _effective_distance(_get_cjxl_cmd() or "cjxl", CJXL_DISTANCE),
        CJXL_EFFORT)
    _log_gen_notes_once(stored, counted)
    return record


def _restamp_args(desc: str, software: str, label: str = "", history: str = "",
                  comment: str = "", record: str = "") -> list:
    """exiftool argfile lines for the record's VISIBLE copies (v2.24.0): the
    new record (`record`, or computed by _next_record) where ENCODE_TAG_MODE
    shows it, and the machine block stripped from every other field holding
    one (user text kept), so no stale d=/e= survives to mislead a later run.
    The record itself goes to the History entry (_history_args(record=...)).

    The chain is append-only and the union of every field that carried it
    (dc:Description, Software, History): replacing it, or dropping the old
    field's chain when the field changes, would silently undercount
    generations in the damaging direction.
    `label` (a file name) only prefixes the orphan-strip log lines.
    """
    if not record:
        record = _next_record(desc, software, history)
    return _visible_record_args(_encode_tag_mode(), record, desc, software, comment,
                                label or "a file")


# ---------------------------------------------------------------------------
# Round-trip verification (decode both sides, compare)
# ---------------------------------------------------------------------------

_VERIFY_CHUNK_ROWS = 512


def _canon_for_compare(*a, **k): return _common._canon_for_compare(_G, *a, **k)


def _decode_jxl_for_verify(*a, **k): return _common._decode_jxl_for_verify(_G, *a, **k)


def _compare_stats(*a, **k): return _common._compare_stats(_G, *a, **k)


def _lossy_psnr_floor(*a, **k): return _common._lossy_psnr_floor(_G, *a, **k)


def _verify_roundtrip_jxl(src_jxl: Path, out_jxl: Path, src_distance,
                          new_distance: float):
    """Does `out_jxl` really hold what `src_jxl` held?

    Pixel-identical only when BOTH ends are lossless (a lossy source re-encoded
    at d=0 goes through the lossless path of the decode it already was, and
    small container-level differences are legitimate). Anything involving a
    lossy target is a brightness + PSNR sanity check: it is there to catch a
    black or scrambled encode, not to grade the compression. Any failure to
    even run the check returns False: this gates an irreversible delete, so
    "could not tell" must mean "keep".
    """
    import numpy as np
    try:
        with tempfile.TemporaryDirectory(prefix="jxl_verify_src_", dir=TEMP_DIR) as tmp1:
            src = _decode_jxl_for_verify(src_jxl, Path(tmp1))
        with tempfile.TemporaryDirectory(prefix="jxl_verify_out_", dir=TEMP_DIR) as tmp2:
            dec = _decode_jxl_for_verify(out_jxl, Path(tmp2))
        # U-32 (round 113): a dtype other than uint8/uint16 raises here.
        src, dec = _canon_for_compare(src), _canon_for_compare(dec)
    except Exception as e:
        return False, f"could not verify: {e}"

    if src.shape != dec.shape:
        return False, f"shape mismatch: source {src.shape} vs decoded {dec.shape}"

    if src_distance == 0 and new_distance == 0:
        # Lossless means lossless. No tolerance, no statistics.
        if np.array_equal(src, dec):
            return True, "pixel-identical"
        return False, "lossless re-encode did not decode back pixel-identical"

    s_mean, d_mean, mse, worst = _compare_stats(src, dec)
    ratio = (d_mean / s_mean) if s_mean > 0 else (1.0 if d_mean == 0 else 0.0)
    psnr = float("inf") if mse <= 0 else 10.0 * math.log10((65535.0 ** 2) / mse)
    # Bounded on BOTH sides: a decode that blows out is just as wrong as one
    # that comes back dark.
    lo = VERIFY_LOSSY_MIN_MEAN_RATIO
    hi = 1.0 / lo if lo > 0 else float("inf")
    detail = f"mean ratio {ratio:.3f}, PSNR {psnr:.1f} dB"
    if not (lo <= ratio <= hi):
        return False, f"{detail} — brightness is not the source's"
    # Round 122 (U-30, the owner's D-7): the floor of the new encode's
    # distance (_lossy_psnr_floor), never below VERIFY_LOSSY_MIN_PSNR.
    floor = _lossy_psnr_floor(new_distance)
    if psnr < floor:
        return False, f"{detail} — below the {floor} dB floor"
    part = _common._wrong_part(worst, new_distance)
    if part:
        return False, f"{detail}, but {part}"
    return True, detail


def _would_skip(jxl_path: Path, final_path: Path) -> bool:
    """Would convert_one report SKIP for this pair?

    Mirrors the decision at the top of convert_one exactly — including its
    TOCTOU fallback, where an unreadable stat means "stale, convert it". Used
    by the dry-run previews: the --delete-skipped would-delete count, so a
    destructive option no longer promises deletions the run performs only for
    outputs it actually (re)writes. Skips that --delete-skipped widens are
    counted again by the caller.
    Round 122 (U-31): an output that cannot be looked at is no skip.
    """
    if _path_state(final_path) != _PATH_PRESENT:
        return False
    if OVERWRITE is False:
        return True
    if OVERWRITE == "smart":
        try:
            return jxl_path.stat().st_mtime <= final_path.stat().st_mtime
        except OSError:
            return False
    return False        # OVERWRITE True: always reconvert, never a skip


# The two questions the code asks about a planned item's action (refactor
# plan 261113, A4; AGENTS.md: a check that must see every planned file has to
# handle "skip_uptodate", the up-to-date items set aside before classification).
_RUNNING_ACTIONS = ("convert", "copy")
_WRITING_ACTIONS = ("convert", "copy", "skip_uptodate")


def _action_runs(action) -> bool:
    """convert_one runs this item now: it is converted or copied."""
    return action in _RUNNING_ACTIONS


def _action_writes(action) -> bool:
    """The item has an output at its destination after the run: written now,
    or an up-to-date one set aside before classification (skip_uptodate)."""
    return action in _WRITING_ACTIONS


# The result statuses the end-of-run summary counts ("aborted" is reported
# apart: those files were never attempted).
_COUNTED_STATUSES = ("ok", "copied", "overwrite", "skipped", "aborted", "error")


def _count_results(results) -> dict:
    """{status: n} for every counted status, plus "uncounted": the (source,
    reason) of each result whose status none of them knows. A new status
    forgotten here is an error, never silence (refactor plan 261113, A4)."""
    counts = {s: 0 for s in _COUNTED_STATUSES}
    uncounted = []
    for src_str, (s, _f) in results.items():
        if s in counts:
            counts[s] += 1
        else:
            uncounted.append((src_str, f"internal: status {s!r} is not counted"))
    counts["uncounted"] = uncounted
    return counts


def _plan_item_would_skip(it) -> bool:
    """Would the real run report SKIP for this planned item?

    Mirrors convert_one's SKIP decision (which never applies to an in-place
    item): an existing, up-to-date output means SKIP, not a conversion. A
    derivative item whose existing output names ANOTHER recipe
    (_FORCE_REDERIVE) is re-derived, not skipped. Used by the dry-run preview
    and by the space preflight, which must not count skips."""
    if it["action"] == "skip_uptodate":
        return True
    return (not it["in_place"] and _action_runs(it["action"])
            and os.path.normcase(str(it["final"])) not in _FORCE_REDERIVE
            and _would_skip(it["src"], it["final"]))


def _derived_keep_note(label):
    """Why an existing derivative that is NOT re-derived is worth a summary
    line: "better" (kept because its encode outranks this run's — only the
    lower-effort setting would re-derive it), "unrecorded" (its label predates
    the distance/effort record), or None."""
    if not REDERIVE_ON_ENCODE_CHANGE or OVERWRITE is True:
        # --overwrite rewrites them anyway: the "run once with --overwrite"
        # hint would be false there.
        return None
    if not REDERIVE_ON_LOWER_EFFORT and _rederive_reason(label, _DERIVED_LABEL, True, True):
        return "better"
    if _split_encode_suffix(label)[1] is None:
        return "unrecorded"
    return None


def _refuse_another_photo(items, workers, strict=False):
    """Round 130 (#1129): an existing output of ANOTHER photo is neither "up
    to date" (an item _mark_up_to_date_items set aside too) nor written over
    (_common._find_other_photos: the rules). A derivative follows its master:
    only "up to date" is judged. Returns (the items left, the refused ones:
    they still veto the deletion of their multi-page siblings)."""
    cases, skips, new_in, masters = [], [], set(), {}
    for it in items:
        aside = it["action"] == "skip_uptodate"
        if it["in_place"] or not (aside or _action_runs(it["action"])):
            continue
        state = _path_state(it["final"])
        if state == _PATH_ABSENT:
            new_in.add(Path(it["src"]).parent)
        if state != _PATH_PRESENT:
            continue
        skip = aside or (_would_skip(it["src"], it["final"])
                         and os.path.normcase(str(it["final"])) not in _FORCE_REDERIVE)
        cases.append(_common._OutputCase(str(it["src"]), it["src"], it["final"], skip, None))

    def moment_of(c):
        masters[c.key] = _common._jxl_says(c.src)
        m = masters[c.key].moment
        return [m] if m else []

    def whose(c, s):
        # The records of the two against each other: a copy carries its master's. One of
        # them can have been mended since (--restamp-moved): the bytes are the same.
        m = masters[c.key]
        if set(m.srcs) & set(s.srcs) or set(m.sums) & set(s.sums):
            return "own"
        return _common._whose_output(c.src, s)

    def same(c):
        """Do the two JXLs hold one photo (_common._settle_skips)? A packed JPEG is copied
        byte for byte."""
        return bool(_jbrd_box_state(c.out) and _common._same_file_bytes(c.src, c.out)
                    or proof(c) is None)

    def copy(c, said):
        # A smaller or sRGB copy of a copy has no record by design.
        return said != "elsewhere" and _common.DERIVED_MARK_PREFIX.encode("ascii") in (
            _common._jxl_plain_boxes(c.out, exif=False)[1] or b"")

    def proof(c):
        """Do the two JXLs hold one photo? Both were made from the same bytes, or
        they are one picture."""
        if set(_common._jxl_says(c.src).sums) & set(_common._jxl_says(c.out).sums):
            return None
        mine, theirs = (_canon_for_compare(_common._jxl_picture(_G, p)) for p in (c.src, c.out))
        if _common._same_picture(mine, theirs, not _common._says_lossy(_G, c.out)):
            return None
        # Or what this run would write has the very picture data of the copy that is there
        # (its master was made again with another date): nothing of that picture is lost.
        if mine.shape == theirs.shape:
            del mine, theirs
            with tempfile.TemporaryDirectory(prefix="jxl_verify_", dir=TEMP_DIR) as tmp:
                again = Path(tmp) / "again.jxl"
                if (_recompress_encode(c.src, again)[0] == "encoded"
                        and _common._codesum_token(again) in {_common._codesum_token(c.out)} - {None}):
                    return None
        return "the two were not made from the same file, nor are they the same picture"

    other, _n = _common._find_other_photos(
        _G, cases, moment_of, lambda c: _common._jxl_says(c.out), workers=workers,
        deleting=DELETE_SOURCE,
        names=lambda c, s: not s.srcs or s.srcs == _common._jxl_says(c.src).srcs, proof=proof,
        unasked=None if DERIVATIVE else _OVER_UNASKED,
        whose=whose, skips=None if DERIVATIVE else skips,
        scene=None if DERIVATIVE else lambda c: _common._other_scene_why(
            lambda: _common._jxl_picture(_G, c.src), lambda: _common._jxl_picture(_G, c.out),
            middle=True))
    # Where this run deletes and drops the folders, its strict guard wants a proof of every
    # output that is there, skipped or not, and names what has none: no probe.
    _common._say_skips(_G, _common._settle_skips(
        _G, [] if strict else skips, other, same, copy, _SKIPS, new_in=new_in, workers=workers,
        packed=lambda c: "line" if _jbrd_box_state(c.out) else ""), "JXL(s)", "JXL", "")
    other = _common._say_other_photos(
        _G, other, "NOT CONVERTED: {n} JXL(s) whose output name is taken by another photo. "
        "Both files of each stay as they are.",
        "Give one of the two another name, move the output to another folder, or choose another "
        "output folder.",
        f"The same photo: a copy follows its master. To make it again with the master's time, "
        f"{_common._alone('JXL')}.")
    return ([it for it in items if str(it["src"]) not in other],
            [it for it in items if str(it["src"]) in other])


def _mark_up_to_date_items(items):
    """Mark the planned items whose output is already up to date as
    "skip_uptodate", BEFORE classification reads anything from them.

    convert_one SKIPs an existing, up-to-date output before it looks at the
    item's action, so neither the encode record nor the jbrd box can change
    the outcome of such an item — reading them was most of a sync's planning
    time. Two stats per item decide it (_would_skip).

    Never on a run that deletes (the delete gate and its multi-page veto must
    see a fully planned item), never with --overwrite (nothing is a skip) and
    never in place (an in-place item is never a skip). A derivative run first
    reads the existing outputs' jxlphoto-derived labels: only an output that is
    this run's own derivative with no reason to re-derive is marked; anything
    else (another recipe, not a derivative, unreadable) goes through the full
    plan and the derivative check in main(), exactly as before.

    Returns (marked, derived "unrecorded" notes, derived "better" notes) — the
    notes are counted into main()'s derivative summary lines."""
    if DELETE_SOURCE or DELETE_SKIPPED or OVERWRITE is True:
        return 0, 0, 0
    cands = [it for it in items
             if not it["in_place"] and _would_skip(it["src"], it["final"])]
    n_unrecorded = n_better = 0
    if DERIVATIVE and cands:
        labels = _read_derived_markers_batch([it["final"] for it in cands])
        kept = []
        for it in cands:
            lab = labels.get(str(it["final"]), False)
            if lab is False or lab is None:
                continue
            if _rederive_reason(lab, _DERIVED_LABEL, REDERIVE_ON_ENCODE_CHANGE,
                                REDERIVE_ON_LOWER_EFFORT):
                continue
            note = _derived_keep_note(lab)
            n_better += note == "better"
            n_unrecorded += note == "unrecorded"
            kept.append(it)
        cands = kept
    for it in cands:
        it["action"] = "skip_uptodate"
        it["category"] = "up to date"
        it["reason"] = "output exists and is up to date"
    return len(cands), n_unrecorded, n_better


# ---------------------------------------------------------------------------
# Output path resolution (modes 0-8). Modes 0/1 are resolved in main().
# ---------------------------------------------------------------------------

def resolve_output(jxl_path: Path, mode: int, input_root: Path,
                   single_file: bool = False):
    # Mode 0: single file in-place — handled in main() before calling this
    # Mode 1: single file -> recompressed_jxl/ subfolder — handled in main()

    def _warn_if_outside(result: Path) -> Path:
        # Modes 4/5 can land OUTSIDE the selected input tree for files at its
        # root — surface that once per file instead of surprising the user
        # later. For a single-FILE run main() passes the file's parent as
        # input_root, and the legitimate mode-4/5 output is a SIBLING of that
        # folder: anchoring at the folder itself flagged every single-file run.
        anchor = input_root.parent if single_file else input_root
        if result is not None and not _is_relative_to(result, anchor):
            logger.warning(f"Output outside input tree: {jxl_path.name} -> {result}")
        return result

    if mode == 2:
        # Flat directory: input_root/photo.jxl
        return input_root / jxl_path.name

    elif mode == 3:
        # Subfolder inside each JXL folder
        return jxl_path.parent / JXL_FOLDER_NAME / jxl_path.name

    elif mode == 4:
        # Rename folder replacing JXL token with JXL_SUFFIX_REPLACE
        old_name = jxl_path.parent.name
        new_name = _replace_suffix_token(old_name, JXL_SUFFIX_TO_REPLACE, JXL_SUFFIX_REPLACE)
        if new_name == old_name:
            new_name = old_name + "_" + JXL_SUFFIX_REPLACE
            logger.warning(f"'{JXL_SUFFIX_TO_REPLACE}' not found as a token in '{old_name}', using '{new_name}'")
        return _warn_if_outside(jxl_path.parent.parent / new_name / jxl_path.name)

    elif mode == 5:
        # Sibling folder next to each JXL folder
        return _warn_if_outside(jxl_path.parent.parent / JXL_FOLDER_NAME / jxl_path.name)

    elif mode == 6:
        # EXPORT_MARKER anchor — only JXLs INSIDE export marker folder
        # Match only path *directory* parts (parts[:-1]); a JXL whose own
        # filename happens to start/end with the marker is not an anchor.
        jxl_path = Path(os.path.abspath(jxl_path))          # A-060
        parts = jxl_path.parts
        marker_lower = EXPORT_MARKER.lower()
        export_idx = _marker_anchor_index(parts[:-1], input_root, marker_lower)
        if export_idx is None:
            return None  # Skip files outside export marker folder

        export_dir = Path(*parts[:export_idx + 1])
        rel_parts = jxl_path.relative_to(export_dir).parts
        if not rel_parts:
            return None  # The marker matched the filename itself; not inside it
        if len(rel_parts) > 1:
            rel = Path(*rel_parts[1:])
        else:
            rel = Path(rel_parts[0])
        return export_dir / EXPORT_JXL_FOLDER / rel

    elif mode == 7:
        # EXPORT_MARKER anchor — only JXLs inside export marker/[subfolder]
        jxl_path = Path(os.path.abspath(jxl_path))          # A-060
        parts = jxl_path.parts
        marker_lower = EXPORT_MARKER.lower()
        export_idx = _marker_anchor_index(parts[:-1], input_root, marker_lower)
        if export_idx is None:
            return None  # Skip files outside export marker folder

        export_dir = Path(*parts[:export_idx + 1])

        if EXPORT_JXL_SUBFOLDER:
            # Case-insensitive like find_jxls_mode7: the finder admits
            # '_EXPORT/jxl' for subfolder 'JXL', so the resolver must too
            # (Path.relative_to is case-sensitive on Linux).
            rel_parts = jxl_path.relative_to(export_dir).parts
            if not rel_parts or rel_parts[0].lower() != EXPORT_JXL_SUBFOLDER.lower():
                return None  # Not inside the specific subfolder
            rel = Path(*rel_parts[1:]) if len(rel_parts) > 1 else Path(jxl_path.name)
        else:
            rel_parts = jxl_path.relative_to(export_dir).parts
            if not rel_parts:
                return None  # The marker matched the filename itself
            rel = Path(*rel_parts[1:]) if len(rel_parts) > 1 else Path(rel_parts[0])

        return export_dir / EXPORT_JXL_FOLDER / rel

    elif mode == 8:
        # In-place recursive: the output REPLACES the source JXL.
        return jxl_path

    raise ValueError(f"Invalid mode: {mode}")


# ---------------------------------------------------------------------------
# File discovery. Inputs and outputs are BOTH .jxl here, so every recursive
# scan skips this tool's own output folder names — otherwise mode 8/2 would
# re-recompress its own output on the next run.
# ---------------------------------------------------------------------------

JXL_EXTS = frozenset({".jxl"})

# The SHIPPED names of this tool's output folders: always skipped too (a run
# with the defaults left such folders before the settings changed).
_RECOMPRESSOR_OUTPUT_FOLDERS = frozenset(
    {"recompressed_jxl", "jxl_recompressed", "jxl_small", "16b_jxl_small"})


def _own_output_folder_names() -> frozenset:
    """This tool's output folder names, lowercased: the shipped ones plus the
    settings as this run has them — CONVERTED_JXL_FOLDER, JXL_FOLDER_NAME,
    JXL_SUFFIX_REPLACE and EXPORT_JXL_FOLDER, which the overlay may change.
    Only the shipped literals used to be read (with EXPORT_JXL_FOLDER): with
    JXL_FOLDER_NAME = "JXL_web" a second run took the first run's outputs as
    new sources (#710, "settings are never hardcoded")."""
    return _RECOMPRESSOR_OUTPUT_FOLDERS | {
        str(n).lower() for n in (CONVERTED_JXL_FOLDER, JXL_FOLDER_NAME,
                                 JXL_SUFFIX_REPLACE, EXPORT_JXL_FOLDER) if n}


def _own_output_folder_names_shown() -> list:
    """The same names as _own_output_folder_names, spelled as the shipped
    names and the settings spell them (R8a S1: a message listed them lowercased;
    the match itself stays case-insensitive), sorted, once each."""
    shown = {}
    for n in ("recompressed_jxl", "JXL_recompressed", "JXL_small", "16B_JXL_small",
              CONVERTED_JXL_FOLDER, JXL_FOLDER_NAME, JXL_SUFFIX_REPLACE,
              EXPORT_JXL_FOLDER):
        if n:
            shown.setdefault(str(n).lower(), str(n))
    return sorted(shown.values(), key=str.lower)


def _is_own_output_path(parts_lower) -> bool:
    """True if any directory part is one of this tool's output folder names
    (_own_output_folder_names: the shipped ones and the settings of this run —
    a custom name would otherwise be re-processed as a source by the next
    run), or carries this tool's output suffix: mode 4's fallback renames a
    folder without the token to <name>_JXL_small (an exact-name set never
    matches those), and a recursive re-run used to re-encode its own output
    there.
    Callers pass only the parts BELOW the input root, so pointing a run AT
    such a folder to compress it again stays legitimate."""
    own = _own_output_folder_names()
    return any(p in own or p.endswith("_" + JXL_SUFFIX_REPLACE.lower())
               for p in parts_lower)


def _has_source_near(path: Path, folder_index: int, suffix: str, cache: dict) -> bool:
    """Is there a source for `path`, which sits in the folder path.parts[
    folder_index] (or below it), where a mode writing that folder would have
    read it: beside the folder (modes 1/3: <A>/<folder>/x from <A>/x) or in a
    sibling folder (modes 4-7: <P>/<folder>/rel from <P>/<sibling>/rel)? The
    source's suffix is `suffix`. For the custom-name warning only (rc8, the
    review of the S5 fix: a folder of this tool's own outputs is the common
    case, and must not warn on every run). `cache` keeps the sibling folders
    of each parent. A folder that cannot be read: True (no warning)."""
    try:
        folder = Path(*path.parts[:folder_index + 1])
        rel = Path(*path.parts[folder_index + 1:]).with_suffix(suffix)
        parent = folder.parent
        if (parent / rel).exists():
            return True
        sibs = cache.get(parent)
        if sibs is None:
            sibs = [e.path for e in os.scandir(parent)
                    if e.is_dir(follow_symlinks=False)
                    and os.path.normcase(e.path) != os.path.normcase(str(folder))]
            cache[parent] = sibs
        return any((Path(sp) / rel).exists() for sp in sibs)
    except OSError:
        return True


def _custom_output_folder(parts_lower):
    """The folder name that ALONE makes _is_own_output_path skip these parts
    when only a custom setting (changed from its shipped name) names it, else
    None (rc8, Fable's S5): a folder of the user's own may carry that name —
    JXL_FOLDER_NAME = "JXL" hid every master in a "JXL" folder, and
    JXL_SUFFIX_REPLACE = "JXL" every folder ending in "_JXL". The skip stays
    (#710: a second run took the first run's outputs as sources); the finder
    says it at WARNING."""
    shipped_suffix = "_jxl_small"
    if any(p in _RECOMPRESSOR_OUTPUT_FOLDERS or p.endswith(shipped_suffix)
           for p in parts_lower):
        return None
    own = _own_output_folder_names()
    suffix = "_" + JXL_SUFFIX_REPLACE.lower()
    return next((p for p in parts_lower if p in own or p.endswith(suffix)), None)


def _iter_jxls(*a, **k): return _common._iter_jxls(_G, *a, **k)


def find_files_mode0(input_path: Path):
    return _iter_jxls(input_path.glob("*"), input_path, copies=True)


def find_jxls_recursive(input_path: Path):
    raw = _iter_jxls(_common._walk_of(_G, input_path), input_path, copies=True)
    # Skip this tool's own output folders BELOW the input root — but never the
    # root itself: pointing the run AT a "recompressed_jxl" folder to compress
    # it again is a legitimate use, and the files there are its direct content.
    filtered = []
    custom_hits, sib_cache = {}, {}
    for f in raw:
        try:
            below = [p.lower() for p in f.relative_to(input_path).parts[:-1]]
        except ValueError:
            below = [p.lower() for p in f.parts[:-1]]
        if not _is_own_output_path(below):
            filtered.append(f)
            continue
        _c = _custom_output_folder(below)
        if _c and not _has_source_near(f, len(f.parts) - 1 - len(below) + below.index(_c),
                                       f.suffix, sib_cache):
            custom_hits[_c] = custom_hits.get(_c, 0) + 1
    skipped = len(raw) - len(filtered)
    if skipped:
        # Name the suffix too: with item 16's fix a folder like
        # "photos_JXL_small" is filtered without matching any of the exact
        # names below, and a user seeing only those names would not recognise
        # their folder in the message.
        logger.info(f"Ignored {skipped} JXL(s) inside recompressor output folders "
                    f"({', '.join(_own_output_folder_names_shown())}, "
                    f"or any folder ending in _{JXL_SUFFIX_REPLACE}) — "
                    f"those are this tool's own outputs")
    if custom_hits:
        logger.warning(
            f"{sum(custom_hits.values())} JXL(s) left out in folder(s) named "
            f"{', '.join(sorted(custom_hits))}, with no source beside them that they could "
            f"be made from: this script's settings name that folder as its own output "
            f"(CONVERTED_JXL_FOLDER, JXL_FOLDER_NAME, JXL_SUFFIX_REPLACE or EXPORT_JXL_FOLDER, "
            f"changed from the shipped name). If they are your own files, point the run at "
            f"that folder or give the setting another name.")
    return filtered


# X-B (2026-11-03 audit): below the export marker, modes 6/7 also skip the
# transcoder's JXL output folders: its JPEG archives sit next to the
# encoder's masters, share their names and resolve to the SAME
# 16B_JXL_small output. (This tool's own folders are _is_own_output_path's.)
# (script, setting, shipped default); the shipped default is skipped too.
_OTHER_TOOL_FOLDER_SOURCES = (
    ("jxl_jpeg_transcoder.py", "EXPORT_JXL_FOLDER", "JXL_jpeg"),
    ("jxl_jpeg_transcoder.py", "JXL_SIBLING_FOLDER", "JXL_jpeg"),
    ("jxl_jpeg_transcoder.py", "CONVERTED_JXL_FOLDER", "converted_jxl"),
)
_OTHER_TOOL_FIXED_FOLDERS = frozenset()
_OTHER_TOOL_SUFFIX_SOURCES = ()
# Every folder the ENCODER writes masters into (modes 6/7, 1, 3/5): never
# skipped, even where another tool uses the same name — the transcoder's
# converted_jxl is also the encoder's mode 1 folder (M1 of the 261103 review).
_MASTER_FOLDER_SOURCES = (
    ("jxl_tiff_encoder.py", "EXPORT_JXL_FOLDER", "16B_JXL"),
    ("jxl_tiff_encoder.py", "CONVERTED_JXL_FOLDER", "converted_jxl"),
    ("jxl_tiff_encoder.py", "JXL_FOLDER_NAME", "JXL_16bits"),
)
_other_tool_folders_cache = None
def _sibling_str_settings(*a, **k): return _common._sibling_str_settings(_G, *a, **k)


def _other_tool_output_folders(*a, **k): return _common._other_tool_output_folders(_G, *a, **k)


def _skip_other_tool_output(*a, **k): return _common._skip_other_tool_output(_G, *a, **k)


def _log_other_tool_skips(*a, **k): return _common._log_other_tool_skips(_G, *a, **k)


def find_jxls_mode6(*a, **k): return _common.find_jxls_mode6(_G, *a, **k)


def find_jxls_mode7(*a, **k): return _common.find_jxls_mode7(_G, *a, **k)


# ---------------------------------------------------------------------------
# Per-file conversion
# ---------------------------------------------------------------------------

_exif_box_rank = _common._exif_box_rank


reorder_jxl_boxes = _common.reorder_jxl_boxes


_capture_output_identity = _common._capture_output_identity


_delete_partial_if_written = _common._delete_partial_if_written


def _disk_full_need(jxl_path: Path) -> int:
    """Best-effort size estimate for _abort_if_disk_full: a source that
    vanishes between the plan and the error handler must not raise a raw
    OSError OUT of the worker's except block (that crashed before this was
    guarded) — 0 simply means nothing new to blame on a full disk."""
    try:
        return jxl_path.stat().st_size
    except OSError:
        return 0


# ---------------------------------------------------------------------------
# Output colour space (--output-icc)
#
# A colour-converted derivative is decoded at 16 bits, converted with
# ImageMagick (relative colorimetric + black point compensation) and re-encoded
# at CJXL_DISTANCE, still 16 bits. The traps these helpers exist to avoid are
# all verified behaviours of magick 7.1.2 / cjxl-djxl 0.12:
#   A1/A2: -strip or png:exclude-chunk removes the iCCP from the converted PNG,
#          and cjxl then tags the pixels as sRGB — silently wrong colours.
#   A3:    a JXL encoded as sRGB decodes to a PNG with an sRGB chunk and NO
#          iCCP; `magick in.png -profile target.icc` then ASSIGNS the target
#          instead of converting. The source profile must always be assigned
#          explicitly before the conversion.
#   A4:    the master's XMP carries the ORIGINAL ICC in base64 (the
#          jxlphoto-iccprofile token; CreatorTool up to v2.18.x); the
#          derivative must replace it with the TARGET profile, or a later decode
#          to TIFF would label the converted pixels with the wrong space.
#   A5:    cjxl 0.12 copies input PNG metadata as Brotli "brob" boxes; the
#          derivative is encoded with `-x strip=exif -x strip=xmp` and gets the
#          master's metadata copied with exiftool afterwards.
# ---------------------------------------------------------------------------

_ICC_D50 = np.array([0.9642, 1.0, 0.8249])
_BRADFORD = np.array([[0.8951, 0.2664, -0.1614],
                      [-0.7502, 1.7135, 0.0367],
                      [0.0389, -0.0685, 1.0296]])


def _icc_s15f16(v) -> bytes:
    return struct.pack(">i", int(round(float(v) * 65536.0)))


def _icc_xyz_tag(xyz) -> bytes:
    return b"XYZ " + b"\0" * 4 + b"".join(_icc_s15f16(c) for c in xyz)


def _build_matrix_trc_icc(description: str, primaries_xy, white_xy, gamma: float) -> bytes:
    """A minimal ICC v2.1 display profile: D50-adapted (Bradford) colorants,
    one gamma curve shared by R/G/B, media white = the native white (the v2
    convention Adobe's own AdobeRGB1998.icc uses — with a D50 wtpt cjxl stores
    D50-adapted 'Custom' primaries instead of the real ones)."""
    def xyz(x, y):
        return np.array([x / y, 1.0, (1.0 - x - y) / y])
    wp = xyz(*white_xy)
    prim = np.column_stack([xyz(*p) for p in primaries_xy])
    m = prim * np.linalg.solve(prim, wp)                      # RGB -> XYZ, native white
    adapt = (np.linalg.inv(_BRADFORD)
             @ np.diag((_BRADFORD @ _ICC_D50) / (_BRADFORD @ wp)) @ _BRADFORD)
    m50 = adapt @ m
    desc_ascii = description.encode("ascii") + b"\0"
    desc = (b"desc" + b"\0" * 4 + struct.pack(">I", len(desc_ascii)) + desc_ascii
            + struct.pack(">II", 0, 0) + struct.pack(">HB", 0, 0) + b"\0" * 67)
    cprt = b"text" + b"\0" * 4 + b"No copyright, use freely\0"
    trc = b"curv" + b"\0" * 4 + struct.pack(">I", 1) + struct.pack(">H", int(round(gamma * 256)))
    tags = [(b"desc", desc), (b"cprt", cprt), (b"wtpt", _icc_xyz_tag(wp)),
            (b"rXYZ", _icc_xyz_tag(m50[:, 0])), (b"gXYZ", _icc_xyz_tag(m50[:, 1])),
            (b"bXYZ", _icc_xyz_tag(m50[:, 2])),
            (b"rTRC", trc), (b"gTRC", trc), (b"bTRC", trc)]
    offset = 128 + 4 + 12 * len(tags)
    table, data, placed = b"", b"", {}
    for sig, body in tags:
        if body not in placed:                    # r/g/bTRC share one element
            while (offset + len(data)) % 4:
                data += b"\0"
            placed[body] = (offset + len(data), len(body))
            data += body
        off, ln = placed[body]
        table += sig + struct.pack(">II", off, ln)
    body = struct.pack(">I", len(tags)) + table + data
    while len(body) % 4:
        body += b"\0"
    header = (struct.pack(">I", 128 + len(body)) + b"lcms" + bytes([2, 0x10, 0, 0])
              + b"mntr" + b"RGB " + b"XYZ " + b"\0" * 12 + b"acsp" + b"MSFT"
              + b"\0" * 20 + struct.pack(">I", 0)
              + b"".join(_icc_s15f16(c) for c in _ICC_D50) + b"\0" * 48)
    if len(header) != 128:
        raise RuntimeError("internal: ICC header is not 128 bytes")
    return header + body


def _adobe_rgb_icc_bytes() -> bytes:
    return _build_matrix_trc_icc("AdobeRGB1998-compatible (jxl-photo)",
                                 [(0.6400, 0.3300), (0.2100, 0.7100), (0.1500, 0.0600)],
                                 (0.3127, 0.3290), 563 / 256)


_generated_srgb_icc = _common._generated_srgb_icc


def _resolve_output_icc(value: str):
    """(label, icc_bytes) for --output-icc, or raise ValueError with the reason.

    Aliases are case-insensitive. A file must be a real RGB profile: a CMYK or
    grey profile cannot be the target of an RGB->RGB conversion, and a random
    file must be refused BEFORE a whole batch fails on it."""
    key = value.strip().lower()
    if key == "srgb":
        try:
            return "sRGB", _generated_srgb_icc()
        except ImportError:
            raise ValueError("--output-icc sRGB needs Pillow (pip install pillow)")
    if key in ("adobergb", "adobe", "adobergb1998"):
        return "AdobeRGB", _adobe_rgb_icc_bytes()
    p = Path(value.strip().strip('"'))
    if not p.is_file():
        raise ValueError(f"--output-icc: not sRGB, AdobeRGB, or an existing file: {value}")
    data = p.read_bytes()
    if len(data) < 128 or data[36:40] != b"acsp":
        raise ValueError(f"--output-icc: {p} is not an ICC profile")
    if data[16:20] != b"RGB ":
        raise ValueError(f"--output-icc: {p} is a {data[16:20].decode(errors='replace').strip()} "
                         f"profile — the target must be an RGB profile")
    return "icc-" + hashlib.md5(data).hexdigest()[:12], data


_png_chunk_types = _common._png_chunk_types


_JXLINFO_NOTES = set()
# The last answers of _jxlinfo_text, keyed by (path, size, mtime): one file is
# asked several times in a row (colour, orientation, delete gate).
_JXLINFO_CACHE = {}
_JXLINFO_CACHE_LOCK = threading.Lock()
_JXLINFO_CACHE_MAX = 256


def _jxlinfo_text(*a, **k): return _common._jxlinfo_text(_G, *a, **k)


def _jxl_is_animation(*a, **k): return _common._jxl_is_animation(_G, *a, **k)


def _carry_source_boxes(*a, **k): return _common._carry_source_boxes(_G, *a, **k)


_codestream_orientation = _common._codestream_orientation


_codestream_head = _common._codestream_head


_header_orientation = _common._header_orientation


def _jxl_orientation(*a, **k): return _common._jxl_orientation(_G, *a, **k)


def _orientation_reset_args(*a, **k): return _common._orientation_reset_args(_G, *a, **k)


_djxl_icc_args = _common._djxl_icc_args


_decoded_in_original_space = _common._decoded_in_original_space


_icc_a2b_only = _common._icc_a2b_only


# ─── Explorer thumbnail (EXPLORER_THUMBNAIL) ─────────────────────────────
# One copy, in jxl_photo_common.py.
THUMB_BOX_UUID = _common.THUMB_BOX_UUID
THUMB_BOX_MARKER = _common.THUMB_BOX_MARKER
_THUMB_HEAD = _common._THUMB_HEAD


_jxl_boxes = _common._jxl_boxes


_codestream_fingerprint = _common._codestream_fingerprint


# Round 115 (U-04): the master's integrity record (jxlphoto-codesum).
CODESUM_PREFIX = _common.CODESUM_PREFIX
_codesum_token = _common._codesum_token
_codesum_values = _common._codesum_values
_codesum_tokens_of = _common._codesum_tokens_of
def _codesum_problem(*a, **k): return _common._codesum_problem(_G, *a, **k)
def _codesum_refusal(*a, **k): return _common._codesum_refusal(_G, *a, **k)
def _own_codesum_problem(*a, **k): return _common._own_codesum_problem(_G, *a, **k)
TAGBOX_PREFIX = _common.TAGBOX_PREFIX
_tagbox_carry_problem = _common._tagbox_carry_problem
def _tagbox_mark_problem(*a, **k): return _common._tagbox_mark_problem(_G, *a, **k)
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
def _reset_not_perfect(*a, **k): return _common._reset_not_perfect(_G, *a, **k)
def _finish_not_perfect(*a, **k): return _common._finish_not_perfect(_G, *a, **k)
_MetadataMismatch = _common._MetadataMismatch
def _log_codesum_none(*a, **k): return _common._log_codesum_none(_G, *a, **k)
def _doubled_xmp(r, *paths) -> str:
    """The property an XMP names twice, as ExifTool tells it, or '': it then
    leaves every XMP edit of the command out, with exit 0, and the file ended
    without its marks. Judged without `paths`."""
    m = re.search(r"Duplicate XMP property: (\S+)",
                  _common._without_paths(f"{r.stderr or ''}\n{r.stdout or ''}",
                                         *(str(p) for p in paths)))
    return m.group(1) if m else ""


def _doubled_xmp_problem(jxl_path) -> str:
    """Why the XMP of `jxl_path`, which names a property twice, cannot be written with
    one value of each, or ''. Two different values: programs do not agree on
    the one that counts (measured: Windows and ImageMagick show the first,
    ExifTool the last of a Rating), so none is chosen."""
    try:
        return _common._xmp_doubled_values(_common._xmp_packets(_G, "jxl", str(jxl_path), {}))
    except Exception as e:
        return f"its XMP cannot be read ({e})"


def _dry_run_replaced(*a, **k): return _common._dry_run_replaced(_G, *a, **k)


_thumbnail_box_fingerprint = _common._thumbnail_box_fingerprint


def _thumbnail_box_misplaced(jxl_path):
    """True when the file's thumbnail box sits AFTER the first codestream box,
    where a reader that stops at the image data never finds it — what
    reorder_jxl_boxes did to it before E-G (2026-11-03 audit) on every
    --restamp-moved / adopt stamp; False otherwise; None when the file cannot
    be read. Only the recompressor's refresh needs it (not a shared helper)."""
    try:
        with open(jxl_path, "rb") as f:
            end = f.seek(0, 2)
            seen_codestream = False
            for typ, pos, hdr, size in _jxl_boxes(f, end):
                if typ in (b"jxlc", b"jxlp"):
                    seen_codestream = True
                elif (typ == b"uuid" and seen_codestream
                      and size - hdr >= 16 + len(THUMB_BOX_MARKER)):
                    f.seek(pos + hdr)
                    head = f.read(16 + len(THUMB_BOX_MARKER))
                    if (head[:16] == THUMB_BOX_UUID
                            and head[16:] == THUMB_BOX_MARKER):
                        return True
    except (OSError, struct.error):
        return None
    return False


def _move_thumbnail_before_codestream(jxl_path) -> None:
    """Put the file's existing thumbnail box back right before the codestream,
    its bytes unchanged (same JPEG, same fingerprint), through
    _write_thumbnail_box. Raises ValueError when there is none."""
    jpeg = fingerprint = None
    with open(jxl_path, "rb") as f:
        end = f.seek(0, 2)
        for typ, pos, hdr, size in _jxl_boxes(f, end):
            if typ == b"uuid" and size - hdr >= 16 + len(THUMB_BOX_MARKER):
                f.seek(pos + hdr)
                payload = f.read(size - hdr)
                if (payload[:16] == THUMB_BOX_UUID
                        and payload[16:16 + len(THUMB_BOX_MARKER)] == THUMB_BOX_MARKER):
                    rest = payload[16 + len(THUMB_BOX_MARKER):]
                    if b"\n" not in rest:
                        raise ValueError("malformed thumbnail box")
                    fp_bytes, jpeg = rest.split(b"\n", 1)
                    fingerprint = fp_bytes.decode("ascii")
                    break
    if jpeg is None:
        raise ValueError("no thumbnail box to move")
    _write_thumbnail_box(jxl_path, jpeg, fingerprint)


_write_thumbnail_box = _common._write_thumbnail_box


_exif_place = _common._exif_place


_JXL_THUMB_CLSID = "{EF830030-FBD6-4B62-BFD4-0DBD590D6135}"
_JXL_THUMB_HANDLER_KEYS = (
    r".jxl\ShellEx\{e357fccd-a995-4576-b01f-234630154e96}",
    r"SystemFileAssociations\.jxl\ShellEx\{e357fccd-a995-4576-b01f-234630154e96}",
)
_jxl_thumb_seen = []


def _jxl_thumb_installed(*a, **k): return _common._jxl_thumb_installed(_G, *a, **k)


def _explorer_thumbnail_wanted(*a, **k): return _common._explorer_thumbnail_wanted(_G, *a, **k)


_pam_header = _common._pam_header
_pam_raw_input = _common._pam_raw_input
_pam_array = _common._pam_array
make_png_bytes = _common.make_png_bytes
_matrix_shaper_transform = _common._matrix_shaper_transform
_convert_matrix_shaper = _common._convert_matrix_shaper


def _make_explorer_thumbnail(*a, **k): return _common._make_explorer_thumbnail(_G, *a, **k)


def _add_explorer_thumbnail(*a, **k): return _common._add_explorer_thumbnail(_G, *a, **k)


def _jxlinfo_colour(jxl_path: Path):
    """('enum' | 'icc' | None, lossy True/False/None) from jxlinfo — a HEADER
    read, no decode. 'enum' = the file's colour space has a native JXL form,
    so cjxl straight from the JXL keeps it; 'icc' = the codestream carries an
    ICC blob, which needs the careful route (_recompress_encode). None when
    jxlinfo is missing or says something unexpected: the careful route then
    decides from a real decode."""
    out = _jxlinfo_text(jxl_path)        # one jxlinfo run per file, shared
    if out is None:
        return None, None
    kind = None
    # libjxl 0.11 writes "Color space: 217872-byte ICC profile, ...": read as an
    # enum, a scanner's master went straight through cjxl (#1144).
    if re.search(r"^(?:Color space: )?\d+-byte ICC profile", out, re.M):
        kind = "icc"
    elif re.search(r"^Color space:", out, re.M):
        kind = "enum"
    m = re.search(r"^JPEG XL image, [^,]*, (lossy|\(possibly\) lossless)", out, re.M)
    lossy = None if not m else (m.group(1) == "lossy")
    return kind, lossy


# {(sha256 of the profile, grey): bool} — one tiny probe per profile per run.
_native_icc_cache = {}


def _tiny_png_with_icc(icc: bytes, grey: bool) -> bytes:
    """A 16x16 16-bit PNG carrying `icc` in an iCCP chunk (a gradient, so the
    encoder has something to encode)."""
    import zlib
    w = h = 16
    ch = 1 if grey else 3
    rows = []
    for y in range(h):
        row = bytearray(b"\x00")
        for x in range(w):
            for c in range(ch):
                row += struct.pack(">H", (x * 4000 + y * 300 + c * 9000) % 65536)
        rows.append(bytes(row))

    def chunk(t, data):
        return (struct.pack(">I", len(data)) + t + data
                + struct.pack(">I", zlib.crc32(t + data) & 0xFFFFFFFF))
    ihdr = struct.pack(">IIBBBBB", w, h, 16, 0 if grey else 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"iCCP", b"icc\x00\x00" + zlib.compress(icc))
            + chunk(b"IDAT", zlib.compress(b"".join(rows)))
            + chunk(b"IEND", b""))


def _icc_has_native_form(icc: bytes, grey: bool) -> bool:
    """Does a LOSSY encode keep pixels carrying this profile in the profile's
    own space? Probed on a 16x16 image (cjxl -d 1, then djxl's
    --icc_out/--orig_icc_out) and cached per profile. False means cjxl would
    store it as an ICC blob, which djxl (and cjxl reading it back) returns as
    LINEAR sRGB: the caller then encodes the pixels tagged sRGB with the
    profile in XMP (the encoder's "skip"), which the toolkit always decodes
    correctly. So does a profile cjxl or djxl fails on, when the same picture
    goes through without it. A probe that could not run (round 130, #1137: a
    full temp disk, a timeout) is no answer: RuntimeError, that file's error,
    and nothing is remembered -- one such failure used to label every later
    master of the run sRGB."""
    key = (hashlib.sha256(icc).hexdigest(), bool(grey))
    hit = _native_icc_cache.get(key)
    if hit is not None:
        return hit
    native = ran = False
    try:
        with tempfile.TemporaryDirectory(dir=TEMP_DIR) as tmp:
            tmp = Path(tmp)
            png, jxl, dec = tmp / "probe.png", tmp / "probe.jxl", tmp / "probe_dec.png"
            png.write_bytes(_tiny_png_with_icc(icc, grey))
            r = _run_captured([_get_cjxl_cmd() or "cjxl", str(png), str(jxl),
                               "-d", "1", "--effort", "1"], CJXL_TIMEOUT)
            if r.returncode == 0 and jxl.exists():
                icc_args, out_icc, orig_icc = _djxl_icc_args(tmp)
                r = _run_captured(["djxl", str(jxl), str(dec)] + icc_args, CJXL_TIMEOUT)
                if r.returncode == 0:
                    ran = True
                    native = _decoded_in_original_space(out_icc, orig_icc) is True
            if not ran:
                png.write_bytes(_png_without_colour_chunks(png.read_bytes()))
                jxl.unlink(missing_ok=True)
                r = _run_captured([_get_cjxl_cmd() or "cjxl", str(png), str(jxl),
                                   "-d", "1", "--effort", "1"], CJXL_TIMEOUT)
                ran = r.returncode == 0 and _run_captured(
                    ["djxl", str(jxl), str(dec)], CJXL_TIMEOUT).returncode == 0
    except Exception as e:
        raise RuntimeError(f"the test of its colour profile could not run ({e}): run "
                           f"again") from e
    if not ran:
        raise RuntimeError("the test of its colour profile could not run (cjxl or djxl failed "
                           "on a picture of 16 x 16 pixels: a full temp disk?): run again")
    _native_icc_cache[key] = native
    return native


_png_iccp = _common._png_iccp


_png_without_colour_chunks = _common._png_without_colour_chunks


_png_stream = _common._png_stream


def _skip_icc_lines(jxl_path: Path, skip_icc: bytes) -> list:
    """[] when the source's XMP already records an ICC (the toolkit decoder
    assigns THAT one, so it keeps describing the pixels exactly as it did for
    the source; a v2.18.x CreatorTool copy moves to the token through
    _legacy_icc_lines), else the jxlphoto-iccprofile line that records
    `skip_icc` — the output's pixels are tagged sRGB and would otherwise lose
    their profile."""
    creator, tokens = _read_creator_and_relation(jxl_path)
    if _carried_icc(creator, tokens):
        return []
    return ["-XMP-dc:Relation+=" + _icc_profile_token(skip_icc)]


def _enum_icc_lines(jxl_path: Path, write_path: Path) -> list:
    """Round 124: the jxlphoto-iccprofile line for a source whose ICC profile
    lives ONLY in its codestream (an ICC blob: a JPEG archive of a camera's
    Adobe RGB JPEG) when cjxl turned it into an enum colour encoding in the
    output -- a lossy encode does that for every profile it can name, and
    the bytes were gone (the verifier's finding on 22 of 67 real JPEG
    archives made into derivatives). The transcoder's lossy JPEG -> JXL does
    the same (_icc_token_lines, U-25). [] when the source carries a profile
    in its XMP already, has no blob, or the output kept a blob. Raises when
    the blob cannot be read back: the file's error, never an output that
    lost its profile silently."""
    try:
        src_h = _header_fields(jxl_path) or {}
        out_h = _header_fields(write_path) or {}
    except (OSError, ValueError):
        return []
    if src_h.get("icc") is not True or out_h.get("icc") is not False:
        return []
    creator, tokens = _read_creator_and_relation(jxl_path)
    if _carried_icc(creator, tokens):
        return []
    blob = _common._codestream_icc_blob(_G, jxl_path)
    if blob is None:
        raise RuntimeError("the source's ICC profile, held only in its codestream, could not "
                           "be read back: the output's colour encoding would lose its bytes")
    return ["-XMP-dc:Relation+=" + _icc_profile_token(blob)]


def _keep_invisible_flag() -> list:
    """--keep_invisible=1 for every LOSSY encode (E4 of the 2026-10-08 audit).
    A 2nd/4th channel reaches cjxl as alpha, and lossy cjxl otherwise rewrites
    the colour wherever it is 0 — for an RGB+IR scan kept as 4 channels, real
    image under the dust. With cjxl 0.13+ also --strip_alpha=0: lossy cjxl
    0.13 drops an all-opaque alpha by default (#670, _keep_alpha_flags). A
    no-op for files without such a channel, and the channel count of a JXL is
    not known here without a decode."""
    if CJXL_DISTANCE <= 0:
        return []
    return ["--keep_invisible=1"] + _keep_alpha_flags(_get_cjxl_cmd() or "cjxl")


def _recompress_encode(jxl_path: Path, write_path: Path) -> tuple:
    """The plain (non-derivative) recompression, colour-safe.

    `cjxl src.jxl out.jxl` is right whenever the source's colour space has a
    native JXL form. It is NOT for a profile without one (table curves,
    scanner LUTs — the real film scans' SFprofT, A2B-only):
      * a LOSSLESS source re-encoded lossy became a "lossy ICC blob", which
        the toolkit decodes through linear sRGB — 27 dB on a real scan;
      * a source that already IS a lossy ICC blob is read by cjxl as LINEAR
        sRGB and written as native linear sRGB with the old ICC still in XMP
        — 18 dB on the real scan, 14 dB synthetic.
    So (mirroring the encoder): a lossy-blob source is never converted (the
    caller copies it verbatim); a source whose profile has no native form is
    decoded in its own space and encoded WITHOUT the profile (pixels tagged
    sRGB, profile in XMP — the encoder's "skip"); everything else goes
    straight through cjxl as before.

    Returns (route, skip_icc): route "encoded" (write_path written) or "blob"
    (nothing written); skip_icc = the profile the pixels are in when they were
    encoded tagged sRGB, else None.
    """
    def _cjxl(inp):
        if inp is jxl_path:
            _refuse_an_old_libjxl(jxl_path)
        cmd = ([_get_cjxl_cmd() or "cjxl", str(inp), str(write_path),
                "-d", str(CJXL_DISTANCE), "--effort", str(CJXL_EFFORT),
                # --container=1 UNCONDITIONALLY: a bare-codestream output is
                # refused by the exiftool restamp ("Will wrap JXL codestream").
                "--container=1",
                # strip=xmp: the restamp copies the source's XMP itself
                # (-tagsfromfile -XMP, as a block), so cjxl's carried copy is
                # redundant — and harmful: with it in place, exiftool ADDS
                # the copied list to the carried one wherever that same
                # call appends an entry (the xmpMM:History+= line), writing
                # every entry twice and doubling the list on every run.
                # EXIF is still carried (plain boxes via -api Compress=0).
                # The coder report for xmp-history has the probe.
                # --num_threads: the share of the cores of each cjxl running at
                # once (V1), as the derivatives' encodes have had since rc5.
                "-x", "strip=xmp"] + _keep_invisible_flag() + _cjxl_buffering_flag()
               + _cjxl_threads_flag())
        r = _run_cjxl_full(cmd)
        if r.returncode != 0:
            raise RuntimeError(f"cjxl: {_stderr_tail(r.stderr)}")

    kind, _lossy = _jxlinfo_colour(jxl_path)
    if kind == "enum":
        _cjxl(jxl_path)
        return "encoded", None
    with tempfile.TemporaryDirectory(dir=TEMP_DIR) as tmp:
        tmp = Path(tmp)
        dec = tmp / "dec.png"
        icc_args, out_icc, orig_icc = _djxl_icc_args(tmp)

        def _decode_png():
            r = _run_captured(["djxl", str(jxl_path), str(dec)] + icc_args, CJXL_TIMEOUT)
            if r.returncode != 0 or not dec.exists():
                raise RuntimeError(f"djxl: {_stderr_tail(r.stderr)}")

        # This decode answers the two profile probes (#674): djxl writes them
        # whatever its output, so the pixels go to memory and are dropped. In
        # two of the three outcomes nothing reads them (cjxl reads the JXL
        # itself); the PNG — 232 MB and 8.6 s of libpng inside djxl for a
        # 45 MP file — is written below only for the "skip" route.
        r = _run_to_memory(["djxl", str(jxl_path), "-", "--output_format=pam"] + icc_args,
                           CJXL_TIMEOUT)
        probed = r.returncode == 0 and bool(r.stdout)
        del r
        if not probed:
            # djxl writes no PAM for some files (32-bit float samples, #683):
            # the PNG decode of before #674 answers the probes then, and only
            # its own failure raises.
            _decode_png()
        same = _decoded_in_original_space(out_icc, orig_icc)
        if same is False:
            _refuse_an_old_libjxl(jxl_path)
            return "blob", None
        if same is None:
            raise RuntimeError("djxl did not report the decoded and original colour "
                               "spaces (--icc_out/--orig_icc_out), so nothing proves "
                               "a re-encode keeps the colours — refusing")
        icc = orig_icc.read_bytes()
        grey = bytes(icc[16:20]) == b"GRAY"
        if CJXL_DISTANCE == 0 or _icc_has_native_form(icc, grey):
            _cjxl(jxl_path)
            return "encoded", None
        if not dec.exists():
            _decode_png()
        skip_png = tmp / "skip.png"
        _png_without_colour_chunks(dec, skip_png)
        _cjxl(skip_png)
        logger.info(f"  >Profile with no native JXL form: re-encoded tagged sRGB "
                    f"with the profile kept in XMP (the encoder's 'skip') | "
                    f"{jxl_path.name}")
        return "encoded", icc


_png_is_grayscale = _common._png_is_grayscale


_png_has_alpha = _common._png_has_alpha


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


_resize_geometry = _common._resize_geometry


def _sharpen_args(*a, **k): return _common._sharpen_args(_G, *a, **k)


_resize_label = _common._resize_label


_derived_label = _common._derived_label


# The derived label's encode record: "sRGB@long2048+screen/d4e9", "/d2e7s"
# when cjxl streamed the encode. A suffix, appended in main() — never inside
# _derived_label, which the transcoder uses too (its derivatives carry no
# distance/effort).
_ENCODE_SUFFIX_RE = re.compile(r"/d([0-9.]+)e(\d+)(s?)$")

# A streamed lossy encode above this effort is this effort's file (cjxl 0.12,
# measured: docs/README_jxl_recompressor.md, "Streaming vs whole-image").
_STREAMED_EFFORT_CAP = 7


def _encode_suffix(distance, effort, floor, buffering=None):
    """'/d<d>e<e>' for the label, plus 's' when cjxl streams the encode
    (`buffering` = the --buffering value cjxl receives, None when it chooses).
    A lossy distance below this cjxl's floor is recorded AS the floor: cjxl
    clamps it to the same output, so 0.01 and 0.05 must not count as a change."""
    d = float(distance)
    if 0 < d < floor:
        d = floor
    streamed = not _cjxl_whole_image(d, int(effort), buffering)
    return f"/d{d:g}e{int(effort)}" + ("s" if streamed else "")


def _split_encode_suffix(label):
    """(recipe, (distance, effort, streamed)) — or (label, None) for a label
    written before the suffix existed. No 's' reads as a whole-image encode."""
    m = _ENCODE_SUFFIX_RE.search(label or "")
    if not m:
        return label, None
    return label[:m.start()], (float(m.group(1)), int(m.group(2)),
                               m.group(3) == "s")


def _encode_rank(enc):
    """Orders two encodes at the SAME distance: higher = a smaller file for the
    same quality target. A streamed lossy encode ranks at most as effort 7 (it
    is that file); at one effort a whole-image encode beats a streamed one."""
    d, e, streamed = enc
    if streamed and d > 0:
        e = min(e, _STREAMED_EFFORT_CAP)
    return (e, not streamed)


def _format_encode(enc):
    return f"d={enc[0]:g} e={enc[1]}" + (" streamed" if enc[2] else "")


def _rederive_reason(stored, wanted, check_encode, lower_effort=False):
    """Why an existing derivative must be re-derived, or None to keep it.
    A recipe change always wins; distance/effort only count when both labels
    record them and check_encode (REDERIVE_ON_ENCODE_CHANGE) is on. At the same
    distance only a better-ranked encode re-derives, unless lower_effort
    (REDERIVE_ON_LOWER_EFFORT) also accepts a worse one."""
    s_recipe, s_enc = _split_encode_suffix(stored)
    w_recipe, w_enc = _split_encode_suffix(wanted)
    # A grey master's derivative (GREY_LABEL, A-110) matches any colour
    # target: a grey image is never converted, so it is not made again.
    if s_recipe != w_recipe and not _common._grey_recipe_equal(
            s_recipe, w_recipe, _OUTPUT_ICC_LABEL):
        return f"derivative recipe changed ({s_recipe} -> {w_recipe})"
    if not check_encode or s_enc is None or w_enc is None:
        return None
    change = (f"encode settings changed ({_format_encode(s_enc)} -> "
              f"{_format_encode(w_enc)})")
    if abs(s_enc[0] - w_enc[0]) > 1e-9:
        return change
    s_rank, w_rank = _encode_rank(s_enc), _encode_rank(w_enc)
    if w_rank > s_rank:
        return change
    # Same rank = the same file (e9s and e7s): never worth an encode. Same
    # effort, recorded whole-image, now streamed: a record without the 's' may
    # predate the mark and BE that streamed encode — keep it.
    if (lower_effort and w_rank < s_rank
            and not (s_enc[1] == w_enc[1] and not s_enc[2] and w_enc[2])):
        return change
    return None


_xmp_icc_from_creator_tool = _common._xmp_icc_from_creator_tool


_carried_icc = _common._carried_icc
_header_fields = _common._header_fields


_icc_profile_token = _common._icc_profile_token


def _legacy_icc_lines(creator: str, tokens, migrate: bool = True) -> list:
    """exiftool lines that take a v2.18.x-style ICC:<base64> out of the
    output's CreatorTool (the copied XMP brought it along), keeping the real
    program name — an empty value removes the tag. With `migrate`, the same
    profile moves to a jxlphoto-iccprofile token when the source carries
    none, so the output keeps it. [] when CreatorTool holds no valid ICC
    (text that merely looks like one is left alone)."""
    legacy = _xmp_icc_from_creator_tool(creator)
    if legacy is None:
        return []
    lines = ["-XMP-xmp:CreatorTool=" + _argfile_safe(_creator_tool_without_icc(creator))]
    if migrate and not any(str(t).startswith(ICC_PROFILE_PREFIX) for t in tokens or ()):
        lines.append("-XMP-dc:Relation+=" + _icc_profile_token(legacy))
    return lines


def _creator_tool_without_icc(text: str) -> str:
    """CreatorTool with every ICC:<base64> blob removed — same regexes as the
    encoder's stale-blob strip (jxl_tiff_encoder.py, 'Strip any stale
    ICC:<base64> blob'), so a trailing ' | Real App' segment is never eaten."""
    s = text or ""
    s = re.sub(r'ICC:[A-Za-z0-9+/=]+(?=\s*(\||$))', '', s, flags=re.MULTILINE).strip()
    if 'ICC:' in s and '|' not in s:
        s = re.sub(r'ICC:[A-Za-z0-9+/=]{64,}', '', s).strip()
    s = re.sub(r'\s*\|\s*$', '', s).strip()
    s = re.sub(r'^\s*\|\s*', '', s).strip()
    s = re.sub(r'\s*\|\s*\|\s*', ' | ', s)
    return s


def _read_creator_and_relation(*a, **k): return _common._read_creator_and_relation(_G, *a, **k)


# What _source_tags read of each source this run (#680), keyed by path, size
# and modification time; files written in the last seconds are never kept.
_SOURCE_TAGS_CACHE = {}


def _resized_dimension_lines(*a, **k): return _common._resized_dimension_lines(_G, *a, **k)


def _decode_in_memory_for_derivative(jxl_path: Path, icc_args: list,
                                     out_icc: Path, orig_icc: Path):
    """The derivative's 16-bit decode without its PNG (#680): djxl writes a
    PAM to stdout, read into memory; returns (magick input args, pixel bytes,
    (width, height)) or None when this file keeps the PNG route. Raises like
    the PNG route when djxl fails.

    The PNG cost 232 MB in TEMP_DIR and 8.6 s of libpng deflate inside djxl
    per 45 MP master, 40% of an sRGB derivative. Only an RGB/RGBA source that
    carries its ICC in XMP (the PNG's iCCP or sRGB chunk names the source
    otherwise), decoded in its own space (a lossy ICC blob takes the float
    PFM route, which needs the PNG's alpha check), with a PAM raw samples can
    carry, takes the new route. Grey stays on the PNG route: without a recipe
    cjxl reads that PNG itself, and with one its grey profile rides from the
    PNG's iCCP into conv.png (raw samples would drop it).

    djxl writes a PAM at the FILE's own depth whatever --bits_per_sample
    says (0.12 and 0.13; only its PNG writer obeys): an 8-bit source, which
    the PNG route widens to 16 bits, keeps that route.

    Anything that goes wrong here (a read, a djxl that fails) returns None:
    the PNG route then runs exactly as before #680 and reports its own
    errors. A djxl that times out raises, as the PNG route's did — it is not
    given a second full timeout."""
    try:
        creator, tokens = _read_creator_and_relation(jxl_path)
        if not _carried_icc(creator, tokens):
            return None
    except Exception:
        return None
    try:
        r = _run_to_memory(["djxl", str(jxl_path), "-", "--output_format=pam"]
                           + list(icc_args), CJXL_TIMEOUT)
    except OSError:
        return None
    if r.returncode != 0 or not r.stdout:
        return None
    if _decoded_in_original_space(out_icc, orig_icc) is not True:
        return None
    head = _pam_header(r.stdout)
    raw = _pam_raw_input(r.stdout)
    if (head is None or raw is None or head[4] not in (b"RGB", b"RGB_ALPHA")
            or head[3] != 65535):
        return None
    return raw[0], raw[1], (head[0], head[1])


def _read_origin_inputs(*a, **k): return _common._read_origin_inputs(_G, *a, **k)
def _origin_unread_of(*a, **k): return _common._origin_unread_of(_G, *a, **k)


_origin_for_output = _common._origin_for_output
_extrasamples_not_alpha = _common._extrasamples_not_alpha
def _thumbnail_from_array(*a, **k): return _common._thumbnail_from_array(_G, *a, **k)
# V2: the Explorer thumbnail the Python colour conversion made of its own
# pixels, (source path, JPEG bytes), for this thread's convert_one; state.
_MEMORY_THUMB = threading.local()


def _fast_colour_png(jxl_path: Path, mem, src_icc: bytes):
    """(PNG bytes for cjxl's stdin, skip_icc) of the memory route's pixels
    converted to --output-icc in Python (FAST_COLOR_CONVERSION), or None when
    this file keeps ImageMagick: a profile _matrix_shaper_transform does not
    reproduce (_colour_transform), pixels that are not 16-bit RGB/RGBA, or a
    failure (warned). skip_icc is the R1 decision of _derive_pixels, taken on the target
    profile itself: a lossy encode of a profile with no native JXL form is
    written tagged sRGB with the profile in XMP."""
    (w, h), pixels = mem[2], mem[1]
    channels, rest = divmod(len(pixels), w * h * 2)
    if rest or channels not in (3, 4):
        return None
    transform = _colour_transform(src_icc)
    if transform is None:
        return None
    try:
        native = (CJXL_DISTANCE <= 0
                  or _icc_has_native_form(_OUTPUT_ICC_BYTES, False))
        img = _convert_matrix_shaper(pixels, w, h, channels, transform)
        if _explorer_thumbnail_wanted(CJXL_DISTANCE == 0):
            # V2: from the converted image, in the target profile — the
            # finished copy is not decoded again for its 768 px.
            with tempfile.TemporaryDirectory(prefix="jxlrec_thumb_", dir=TEMP_DIR) as _t:
                _MEMORY_THUMB.jpeg = (str(jxl_path), _thumbnail_from_array(
                    img, _OUTPUT_ICC_BYTES, _t, jxl_path.name))
        png = make_png_bytes(img, _OUTPUT_ICC_BYTES if native else None)
    except Exception as e:
        logger.warning(f"  >Colour conversion in Python failed ({e}): using "
                       f"ImageMagick | {jxl_path.name}")
        return None
    if not native:
        logger.info(f"  >Profile with no native JXL form: derivative encoded "
                    f"tagged sRGB with the profile kept in XMP | {jxl_path.name}")
    logger.debug(f"  >Colour converted in Python (matrix/shaper) | {jxl_path.name}")
    return png, (None if native else _OUTPUT_ICC_BYTES)


def _derive_pixels(jxl_path: Path, write_path: Path) -> tuple:
    """Decode at 16 bits, apply the derivative recipe, re-encode.

    The recipe is any of: colour conversion to --output-icc, a Lanczos resize,
    Lab-L sharpening. The SOURCE profile is always assigned explicitly (trap
    A3): the encoder's original ICC carried in XMP (_carried_icc) — exactly
    what jxl_tiff_decoder attaches to the same pixels — else the iCCP djxl
    wrote (extracted to a file for magick), else sRGB (djxl writes an sRGB
    chunk, no iCCP, for sRGB-encoded files). Without --output-icc there is no
    conversion: the source profile is re-assigned after the Lab sharpening pass
    (trap B2), which drops it. Grey images are never colour-converted (no gamut
    to map; an RGB profile on a single channel is invalid — same rule as the
    transcoder), but resize and sharpening still apply.

    A lossy file carrying a whole ICC blob (a table-curve profile) decodes to
    LINEAR sRGB / linear grey instead of its own space: the source is then a
    float PFM decode with djxl's profile assigned, converted to the target —
    and a grey one back to its own grey profile.

    A profile with no native JXL form (table curves, scanner LUTs) would be
    written as a lossy ICC blob, which the toolkit decodes through linear
    sRGB: the encoded image is then the pixels tagged sRGB with the profile in
    XMP (the encoder's "skip"), and skip_icc names that profile. A conversion
    INTO an A2B-only profile (input/scanner profile, no B2A) is refused: it
    cannot be done faithfully.

    Returns (converted, size, skip_icc): converted True only for a colour
    conversion (the jxlphoto-iccprofile token then carries the TARGET
    profile); size is the
    resized (w, h) or None; skip_icc the profile bytes when the pixels were
    encoded tagged sRGB, else None. _derivative_metadata_args takes both instead of guessing again
    from the jxlphoto-grayscale marker: a grey JXL that does not carry the
    marker (not written by this toolkit) was left unconverted here but got the
    RGB target profile stamped into its CreatorTool.
    """
    # A-038: djxl, the memory route and ImageMagick all take the FIRST frame
    # of an animation; the derivative was an image of one frame, reported
    # DERIVE OK. Refused before anything is written.
    if _jxl_is_animation(jxl_path):
        raise RuntimeError(_common._ANIMATION_DERIVATIVE_MSG)
    with tempfile.TemporaryDirectory(dir=TEMP_DIR) as tmp:
        tmp = Path(tmp)
        dec_png = tmp / "dec.png"
        # ImageMagick's PNG for cjxl stays in memory (v2.31.0): it was conv.png
        # in TEMP_DIR, up to 270 MB written and read back per 45 MP derivative.
        magick_png = None
        icc_args, out_icc, orig_icc = _djxl_icc_args(tmp)
        # The pixels in memory when nothing needs the PNG (#680).
        mem = _decode_in_memory_for_derivative(jxl_path, icc_args, out_icc, orig_icc)
        if mem is None:
            r = _run_captured(["djxl", str(jxl_path), str(dec_png), "--bits_per_sample=16"]
                              + icc_args, CJXL_TIMEOUT)
            if r.returncode != 0 or not dec_png.exists():
                raise RuntimeError(f"djxl: {_stderr_tail(r.stderr)}")
        # A lossy JXL carrying a whole ICC blob (table-curve profile) decodes
        # to LINEAR sRGB, not to the file's own space: the PNG must NOT be
        # labelled with the XMP ICC. The source then becomes a float PFM
        # decode with djxl's own profile assigned explicitly. (The memory
        # route is only taken for RGB pixels in the file's own space.)
        # Neither profile written: nothing proves the space, as in
        # _recompress_encode and the decoder (rc7, the targeted review's O1:
        # read as "the file's own space", the XMP ICC was assigned).
        _space = None if mem is not None else _decoded_in_original_space(out_icc, orig_icc)
        if mem is None and _space is None:
            raise RuntimeError("djxl did not report the decoded and original colour "
                               "spaces (--icc_out/--orig_icc_out), so nothing proves "
                               "a derivative keeps the colours — refusing")
        blob = mem is None and _space is False
        grey = mem is None and _png_is_grayscale(dec_png)
        # #695: an extra channel that is NOT alpha — a scanner's IR, which JPEG
        # XL stores as alpha (its jxlphoto-extrasamples marker says so) — is
        # left out of the derivative: Lanczos weighted the colour by it and the
        # copy came out RGBA, the IR read as transparency.
        # _derivative_metadata_args drops the marker on the same rule.
        if mem is not None:
            _has_alpha = len(mem[1]) // (mem[2][0] * mem[2][1] * 2) == 4
        else:
            _has_alpha = not blob and _png_has_alpha(dec_png)
        _ir = bool(_has_alpha) and _extrasamples_not_alpha(
            _read_creator_and_relation(jxl_path)[1])
        converted = False
        size = None
        fast = None
        if grey and not blob and not _ir and not (RESIZE_MODE or SHARPEN != "none"):
            logger.info(f"  >Grayscale image: encoded without colour conversion | {jxl_path.name}")
            enc_in = dec_png
        else:
            args = ["-alpha", "off"] if _ir else []
            src_icc = None
            out_profile = None
            magick_in = dec_png
            if blob:
                if _png_has_alpha(dec_png):
                    # The float PFM carries no alpha, and alpha is not
                    # colour-managed: merging it back through the recipe
                    # (resize/sharpen) is not implemented. Fail closed
                    # rather than silently dropping the channel.
                    raise RuntimeError(
                        "lossy ICC blob with an alpha channel: the correct "
                        "decode goes through a float PFM, which has no alpha "
                        "— refusing to derive (decode to TIFF instead)")
                dec_pfm = tmp / "dec.pfm"
                float_icc = tmp / "float_out.icc"
                r = _run_captured(["djxl", str(jxl_path), str(dec_pfm),
                                   f"--icc_out={float_icc}"], CJXL_TIMEOUT)
                if r.returncode != 0 or not dec_pfm.exists():
                    raise RuntimeError(
                        f"djxl float decode: {_stderr_tail(r.stderr)}")
                logger.info(f"  >ICC blob in a lossy file: deriving from the "
                            f"float decode, CONVERTED from djxl's linear output "
                            f"| {jxl_path.name}")
                magick_in = dec_pfm
                # Assign djxl's own profile — never the XMP ICC, which
                # describes the ORIGINAL space these pixels are not in.
                args += ["-profile", str(float_icc)]
            if grey and blob:
                # A grey master with a table-curve grey profile (Photoshop
                # "Dot Gain", scanner LUTs) decodes to LINEAR grey just like
                # the RGB case. Grey is never colour-converted, so go back to
                # the file's own grey profile (djxl's --orig_icc_out: always
                # single-channel, unlike an XMP ICC that could be RGB). The
                # copied XMP ICC keeps describing these pixels.
                if _icc_a2b_only(orig_icc.read_bytes()):
                    raise RuntimeError(_A2B_ONLY_TARGET_MSG)
                args += ["-intent", "Relative", "-black-point-compensation",
                         "-profile", str(orig_icc)]
                out_profile = orig_icc
            elif not grey:
                creator, _tokens = _read_creator_and_relation(jxl_path)
                if blob:
                    if OUTPUT_ICC:
                        args += ["-intent", "Relative", "-black-point-compensation",
                                 "-profile", str(_OUTPUT_ICC_PATH)]
                        converted = True
                        out_profile = _OUTPUT_ICC_PATH
                    else:
                        # "keep" derivative: re-assigning linear sRGB would
                        # leave the master's space, so CONVERT to the original
                        # ICC (XMP, else the file's own as djxl reported it).
                        # converted stays False: the copied XMP already
                        # carries that same ICC.
                        src_icc = _carried_icc(creator, _tokens)
                        if src_icc:
                            orig_path = tmp / "orig_target.icc"
                            orig_path.write_bytes(src_icc)
                        else:
                            orig_path = orig_icc
                        if _icc_a2b_only(orig_path.read_bytes()):
                            raise RuntimeError(_A2B_ONLY_TARGET_MSG)
                        args += ["-intent", "Relative", "-black-point-compensation",
                                 "-profile", str(orig_path)]
                        out_profile = orig_path
                else:
                    src_icc = _carried_icc(creator, _tokens)
                    # Read only when there is no XMP ICC: the memory route
                    # has no PNG, and always an XMP ICC.
                    chunks = () if src_icc else _png_chunk_types(dec_png)
                    if src_icc:
                        src_path = tmp / "src.icc"
                        src_path.write_bytes(src_icc)
                        args += ["+profile", "*", "-profile", str(src_path)]
                    elif "iCCP" in chunks:
                        # djxl's own iCCP, read from the chunk and assigned
                        # explicitly (#635): reading a PNG, ImageMagick drops
                        # an iCCP it recognises as a standard sRGB profile.
                        _icc = _png_iccp(dec_png)
                        if not _icc:
                            raise RuntimeError(
                                "the decoded PNG's iCCP profile could not be read — "
                                "refusing to guess the source colour space")
                        src_path = tmp / "src_iccp.icc"
                        src_path.write_bytes(_icc)
                        args += ["+profile", "*", "-profile", str(src_path)]
                    elif "sRGB" in chunks:
                        src_path = _SRGB_ICC_PATH
                        args += ["+profile", "*", "-profile", str(src_path)]
                    else:
                        raise RuntimeError("cannot tell the source colour space (no XMP ICC, "
                                           "no iCCP, no sRGB chunk) — refusing to guess")
                    if OUTPUT_ICC:
                        args += ["-intent", "Relative", "-black-point-compensation",
                                 "-profile", str(_OUTPUT_ICC_PATH)]
                        converted = True
                        out_profile = _OUTPUT_ICC_PATH
                    else:
                        out_profile = src_path
            if RESIZE_MODE:
                w, h = mem[2] if mem is not None else _png_size(dec_png)
                geom = _resize_geometry(w, h, RESIZE_MODE, RESIZE_VALUE, ALLOW_UPSCALE)
                if geom:
                    args += ["-filter", "Lanczos", "-resize", f"{geom[0]}x{geom[1]}!"]
                    size = geom
                else:
                    logger.info(f"  Already smaller than the target — kept at "
                                f"{w}×{h} | {jxl_path.name}")
            sharp = _sharpen_args(SHARPEN, SHARPEN_SIGMA, SHARPEN_GAIN,
                                  SHARPEN_THRESHOLD, grey=grey)
            args += sharp
            if sharp and not grey:
                # B2: `-colorspace Lab ... -colorspace sRGB` drops the ICC
                # profile; re-assign the one that describes the pixels now.
                args += ["-profile", str(out_profile)]
            if (FAST_COLOR_CONVERSION and mem is not None and converted and src_icc
                    and not blob and not grey and not _ir and not RESIZE_MODE
                    and SHARPEN == "none"):
                fast = _fast_colour_png(jxl_path, mem, src_icc)
            if fast is not None:
                mem = None          # the converted image is in the PNG now
                enc_in = None
            else:
                # The PNG to stdout, read into memory (_run_to_memory): ImageMagick
                # reads its whole input before it writes, so the raw pixels go
                # in first and the PNG comes out after.
                if mem is None:
                    cmd = (["magick", str(magick_in)] + args
                           + ["-depth", "16"] + _TEMP_PNG_ARGS + ["png:-"])
                    r = _run_to_memory(cmd, CJXL_TIMEOUT)
                else:
                    cmd = (["magick"] + mem[0] + args
                           + ["-depth", "16"] + _TEMP_PNG_ARGS + ["png:-"])
                    r = _run_to_memory(cmd, CJXL_TIMEOUT, input=mem[1])
                    mem = None          # the pixels are ImageMagick's now
                if r.returncode != 0 or not r.stdout:
                    raise RuntimeError(f"magick: {_stderr_tail(r.stderr)}")
                if (not grey or blob) and "iCCP" not in _png_chunk_types(r.stdout):
                    # Traps A1/A2: without the profile cjxl would silently tag the
                    # converted pixels as sRGB. Never let that reach the archive.
                    raise RuntimeError("ImageMagick wrote the converted image without its ICC "
                                       "profile — refusing to encode it as the wrong colour space")
                magick_png = r.stdout
                r = None
                enc_in = None
        skip_icc = None
        stdin_png = None
        if fast is not None:
            stdin_png, skip_icc = fast
        else:
            stdin_png, magick_png = magick_png, None
        if fast is None and CJXL_DISTANCE > 0:
            _icc_in = _png_iccp(stdin_png if stdin_png is not None else enc_in)
            if _icc_in and not _icc_has_native_form(
                    _icc_in, bytes(_icc_in[16:20]) == b"GRAY"):
                # R1 (2026-10-08 audit): with the profile in iCCP cjxl would
                # write a lossy ICC blob — read back through linear sRGB (27 dB
                # on a real scan with its A2B-only profile). Encode the pixels
                # tagged sRGB instead; the profile rides in XMP
                # (the jxlphoto-iccprofile token).
                if stdin_png is not None:
                    stdin_png = _png_without_colour_chunks(stdin_png)
                else:
                    skip_png = tmp / "skip.png"
                    _png_without_colour_chunks(enc_in, skip_png)
                    enc_in = skip_png
                skip_icc = _icc_in
                logger.info(f"  >Profile with no native JXL form: derivative encoded "
                            f"tagged sRGB with the profile kept in XMP | {jxl_path.name}")
        cjxl_cmd = ([_get_cjxl_cmd() or "cjxl",
                     "-" if stdin_png is not None else str(enc_in), str(write_path),
                     "-d", str(CJXL_DISTANCE), "--effort", str(CJXL_EFFORT),
                     "--container=1", "-x", "strip=exif", "-x", "strip=xmp"]
                    + _keep_invisible_flag() + _cjxl_buffering_flag() + _cjxl_threads_flag())
        r = _run_cjxl_full(cjxl_cmd, input=stdin_png)
        used_python = fast is not None
        stdin_png = fast = None         # release the PNG
        if r.returncode != 0:
            raise RuntimeError(f"cjxl: {_stderr_tail(r.stderr)}")
        if converted:
            _count_colour_route("python" if used_python else "magick")
    return converted, size, skip_icc


_A2B_ONLY_TARGET_MSG = (
    "this lossy file stores an ICC blob whose profile has A2B tables but no B2A "
    "(an input/scanner profile): its pixels decode as linear sRGB and nothing can "
    "convert them back INTO that profile faithfully (the way back falls to the "
    "matrix/TRC — 27 dB on a real scan). Derive from the lossless master, or "
    "with --output-icc to a working space such as sRGB")


_collapse_list_reset = _common._collapse_list_reset


def _derivative_metadata_args(jxl_path: Path, converted: bool = True,
                              size=None) -> list:
    """exiftool lines that turn the copied master metadata into a derivative's:
    - dc:Relation: drop jxlphoto-src/srcsum (a derivative must never prove the
      original is archived — trap A7), drop any old jxlphoto-derived and the
      page-level icc:inherited flag, add jxlphoto-derived:<recipe>;
    - dc:Relation: drop the master's jxlphoto-codesum too (round 115:
      convert_one adds the derivative's own);
    - the jxlphoto-iccprofile token: replaced by the TARGET profile when the
      pixels were colour-converted, so the decoder labels a decoded TIFF with
      the colour space the pixels are really in (trap A4). When they were not
      (`converted` False: a grey image or a resize/sharpening-only recipe) the
      copied one is kept — it still describes the pixels;
    - CreatorTool: a v2.18.x ICC:<b64> blob is taken out (_legacy_icc_lines),
      moved to the token when the pixels were not converted;
    - pixel dimensions: corrected to the resized output's own (the XMP pair
      only when the source already carried it).
    """
    creator, tokens = _read_creator_and_relation(jxl_path)
    # Round 115: the master's integrity record names ITS codestream; the
    # derivative gets its own (convert_one).
    # Round 123: a derivative carries no tag box (_carry_source_boxes), so
    # not its mark either.
    drop = (SRC_PREFIX, SRCSUM_PREFIX, _common.STAMPED_PREFIX, _common.ONLY_PREFIX, _common.WAS_PREFIX,
            DERIVED_XMP_PREFIX, CODESUM_PREFIX, TAGBOX_PREFIX)
    if converted:
        drop = drop + (ICC_PROFILE_PREFIX,)
    if _extrasamples_not_alpha(tokens):
        # #695: _derive_pixels left that channel (a scanner's IR) out.
        drop = drop + (_common._EXTRASAMPLES_TOKEN,)
    keep = [t for t in tokens
            if t and not t.startswith(drop)
            and t not in (ICC_INHERITED_XMP_FLAG, EXIF_INHERITED_XMP_FLAG)]
    lines = ["-XMP-dc:Relation="]
    lines += ["-XMP-dc:Relation+=" + _argfile_safe(t) for t in keep]
    label = _DERIVED_LABEL
    if not converted and _OUTPUT_ICC_LABEL and label.startswith(_OUTPUT_ICC_LABEL):
        # A-110: a grey image is never colour-converted; its label does not
        # name the target ("sRGB" said a conversion that never happened).
        label = _common.GREY_LABEL + label[len(_OUTPUT_ICC_LABEL):]
    lines.append("-XMP-dc:Relation+=" + DERIVED_XMP_PREFIX + label)
    if converted:
        lines.append("-XMP-dc:Relation+=" + _icc_profile_token(_OUTPUT_ICC_BYTES))
    lines += _legacy_icc_lines(creator, keep, migrate=not converted)
    if size:
        lines += _resized_dimension_lines(jxl_path, size)
    return lines


def _source_exif_block(jxl_path: Path) -> "bytes | None":
    """Round 120 (U-18, B-2a): the source's EXIF block AS STORED (TIFF
    header first), None when it has none -- an Exif box holding nothing
    after its offset too (round 120's check, N-2: dev20 recompressed such a
    file). A source whose EXIF cannot be read as stored (a Brotli box
    ExifTool could not open, a box cut short, content that is no TIFF
    header) is the file's error: "cannot tell" is never "no EXIF", and the
    old tag copy rewrote what it read."""
    try:
        blob = _common._exif_blob_of(_G, str(jxl_path), "jxl")
    except (_common._RawTiffError, OSError) as e:
        raise RuntimeError(f"the source's EXIF could not be read as stored ({e})") from e
    if not blob:
        return None
    if blob[:2] not in (b"II", b"MM"):
        raise RuntimeError("the source's Exif box holds no EXIF block (no TIFF header): "
                           "its EXIF could not be read as stored")
    return blob


def _exif_block_arg(blob: bytes, tmp_dir) -> str:
    """`-Exif<=<tmp_dir>/src.exif.bin`: a fixed name (ExifTool expands a '%'
    in a `<=` name, #550, and the temp folder never holds one, JP-22)."""
    path = Path(tmp_dir) / "src.exif.bin"
    path.write_bytes(blob)
    return f"-Exif<={path}"


# Round 120's check (M-1/M-2), one copy in the common module since round 121
# (the transcoder's exports make the same edits).
_SWAP_SIZE_ARGS = _common._SWAP_SIZE_ARGS
_exif_edits_of = _common._exif_edits_of


def _edited_exif_block(blob: bytes, r2_args, mode: str, record: str) -> bytes:
    """The source's block with the metadata command's EXIF edits made in it
    (_exif_edits_of, _exif_block_edited). Software (`--encode-tag software`,
    or an old record taken out of it) is computed from the block's OWN value,
    as stored (N-3: the reading had lost a firmware's padding spaces); a
    block without one gets the command's value. _RawTiffError when the block
    cannot be edited."""
    edits, _other = _exif_edits_of(r2_args)
    if "software" in edits:
        _bo, dirs = _common._exif_blob_dirs(blob)
        t = dirs["IFD0"].get(305)
        if t is None:
            new = edits["software"].encode("utf-8")
        elif t.type != 2 or t.value is None:
            raise _common._RawTiffError("the block's Software is not text")
        else:
            raw = bytes(t.value).rstrip(b"\x00").decode("utf-8", "surrogateescape")
            text, _orphans = _record_field_value(mode, record, raw, "software")
            new = False if text == raw else text.encode("utf-8", "surrogateescape")
        edits["software"] = new
    return _common._exif_block_edited(blob, **edits)


_drop_exif_boxes = _common._drop_exif_boxes


def _minor_hint(r, write_path) -> str:
    """ExifTool's words for a failed metadata write, plus the way out when it
    refused over an error it calls minor (maker notes it cannot parse,
    usually -- the owner's D-8) and EXIFTOOL_IGNORE_MINOR is off. Judged
    without the output's path (A-1: a folder named "[minor] scans")."""
    tail = _stderr_tail(r.stderr)
    text = _common._without_paths(f"{r.stderr or ''}\n{r.stdout or ''}", str(write_path))
    if "[minor]" in text and not EXIFTOOL_IGNORE_MINOR:
        tail += (" -- an error ExifTool calls minor (maker notes it cannot parse, "
                 "usually): --exiftool-ignore-minor writes past it (never with "
                 "--delete-source or in place)")
    return tail


def _note_unchecked_maker_note(results, write_path, name) -> None:
    """With EXIFTOOL_IGNORE_MINOR (-m), a write that went past maker notes
    ExifTool could not parse: said once per file, because that block reached
    the output unchecked (the decoder's METADATA WRITTEN UNCHECKED line)."""
    if not EXIFTOOL_IGNORE_MINOR:
        return
    for r in results:
        if r is None or r.returncode != 0:
            continue
        text = _common._without_paths(f"{r.stderr or ''}\n{r.stdout or ''}",
                                      str(write_path))
        if re.search(r"maker ?notes?", text, re.IGNORECASE):
            logger.warning(f"  METADATA WRITTEN UNCHECKED (-m) | {name} | exiftool could "
                           f"not parse the maker notes and carried them over as they are")
            return


def _origin_marker_lines(jxl_path: Path, has_record: bool) -> list:
    """The dc:Relation line giving a re-encoded output its jxlphoto-origin when
    the source has none and is clean: 'jpeg' for a jbrd source (the JPEG it
    reconstructs is the first master), 'jxl-lossy'/'jxl-lossless' for a JXL no
    toolkit script wrote (as jxlinfo reads its header; 'jxl' when it cannot
    tell). An inherited origin is already carried by the XMP block copy
    (and kept by _derivative_metadata_args), so nothing is added then."""
    # A box that cannot be read: never write a mark into what may be a jbrd
    # container — an error for the file (A-013's family).
    _jb = _jbrd_box_state(jxl_path)
    if _jb is None:
        raise RuntimeError("the source could not be read to tell whether it is a "
                           "lossless JPEG archive (jbrd) — locked by another program, "
                           "or gone? Run again")
    try:
        if _jb:
            fresh = "jpeg"
        else:
            # jxlinfo reads the header: XYB means lossy for certain; no XYB
            # means the LAST encode was lossless (the history before it is
            # unknown). No jxlinfo, or an answer it could not parse: plain jxl.
            _kind, _lossy = _jxlinfo_colour(jxl_path)
            fresh = {True: "jxl-lossy", False: "jxl-lossless"}.get(_lossy, "jxl")
    except Exception:
        return []
    tokens, record = _read_origin_inputs(jxl_path)
    value, inherited = _origin_for_output(tokens, has_record or record, fresh)
    if value is None or inherited:
        return []
    return ["-XMP-dc:Relation+=" + ORIGIN_PREFIX + _argfile_safe(value)]


def _refuse_an_old_libjxl(jxl_path: Path) -> None:
    """What a re-encode of this JXL would lose without a word with a cjxl
    before 0.12: that file's error instead.
    Its colours (#1144): a lossy JXL that holds its profile whole. Its new
    record would name a profile the pixels are not in (15 dB, exit 0).
    Its orientation (round 131): such a cjxl takes a JXL's pixels as they are
    stored and drops the orientation in its codestream (measured with 0.11.2,
    orientations 2 to 8; the routes that decode with djxl first are right)."""
    exe = _get_cjxl_cmd() or "cjxl"
    v = _tool_version(exe)
    if v is None or v[:2] >= (0, 12):
        return
    h = _header_fields(jxl_path) or {}
    if h.get("icc") is not False and h.get("xyb") is not False:
        raise RuntimeError(
            f"libjxl {'.'.join(map(str, v))} would lose this photo's colours ("
            + ("a lossy JXL that holds its colour profile whole" if h.get("icc") and h.get("xyb")
               else "its colour profile cannot be read")
            + f"): use libjxl 0.12 or newer for copies ({_common._setup_command()}); nothing was "
              f"made from it")
    o = _jxl_orientation(jxl_path)
    if o != 1:
        raise RuntimeError(
            f"libjxl {'.'.join(map(str, v))} would turn this photo ("
            + (f"orientation {o} in its picture data" if o else "its orientation cannot be read")
            + f"): use libjxl 0.12 or newer for copies ({_common._setup_command()}); nothing was "
              f"made from it")


def _orientation_marker_lines(jxl_path: Path) -> list:
    """The dc:Relation line recording the EXIF Orientation (2-8) the source's
    CODESTREAM carries (ORIENTATION_PREFIX): the re-encode turns the pixels
    upright and its own codestream says 1. Nothing when the codestream says 1,
    when neither jxlinfo nor the header read could tell (_jxl_orientation),
    or when the source already carries the token
    (written once; the XMP copy carries it)."""
    o = _jxl_orientation(jxl_path)
    if o in (None, 1):
        return []
    # A read that fails raises (R2, A-012): read as "no token", the marker
    # was written again next to the one the XMP copy carries.
    _creator, tokens = _read_creator_and_relation(jxl_path)
    if any(t.startswith(ORIENTATION_PREFIX) for t in tokens):
        return []
    return ["-XMP-dc:Relation+=" + ORIENTATION_PREFIX + str(o)]


def convert_one(jxl_path: Path, write_path: Path, final_path: Path,
                action: str, in_place: bool, desc: str, software: str,
                src_distance, history: str = "", comment: str = "",
                unrecorded: int = 0):
    """Recompress (or verbatim-copy) one JXL.

    action: "convert" (cjxl re-encode + metadata restamp) or "copy" (verbatim
    bytes — the downgrade/jbrd policy answer: zero generation loss).

    Returns (str(jxl_path), status, str(final_path)) with status in
    ok/copied/overwrite/skipped/aborted/error. The in-place replace itself is
    done by process_group after this returns — here we only build and verify
    the replacement at write_path.
    """
    n, total = next_count()
    # Initialized BEFORE any statement that can raise so the except handler
    # always has them (same pattern as the encoder and the transcoder): a
    # failed conversion must never leave its partial output behind — without
    # staging it sits at the FINAL path, where the next sync run would treat
    # it as a finished archive and skip the file forever; in place it sits
    # next to the source as <uuid>_name.tmp, which no scan adopts as a NEW
    # input (and the REPLACE FAILED paths clean it up).
    output_dirty = False
    _pre_identity = _capture_output_identity(write_path, final_path)
    _MEMORY_THUMB.jpeg = None           # V2: never an earlier file's
    try:
        if _aborted():
            return (str(jxl_path), "aborted", str(final_path))

        if (not in_place
                and os.path.normcase(str(final_path)) not in _FORCE_REDERIVE
                and _would_skip(jxl_path, final_path)):
            logger.info(f"[{n}/{total}] SKIP (exists) | {jxl_path.name}")
            return (str(jxl_path), "skipped", str(final_path))

        # Captured BEFORE any write: without staging the output IS written at
        # final_path, so checking existence afterwards would always read True.
        # Round 122 (U-31): an output whose state cannot be read is the file's
        # error, nothing written (never "absent").
        _out_state = _path_state(final_path)
        if _out_state == _PATH_UNREADABLE:
            logger.error(f"[{n}/{total}] ERROR | {jxl_path.name} | the existing output "
                         f"{final_path.name} cannot be looked at (access denied?): "
                         f"nothing was written and the source is kept")
            return (str(jxl_path), "error",
                    f"the existing output {final_path.name} cannot be looked at: "
                    f"nothing written, source kept")
        existed_before = _out_state == _PATH_PRESENT

        # Round 115 (U-04): nothing is made from a master whose codestream is
        # not the one its integrity record names (a bit changed in a lossless
        # codestream can decode with exit 0 and other pixels), nor from one
        # that cannot be checked; it is never replaced in place either. One
        # without a record (written before 2.31.1) goes on as before.
        # Checker N-8: a read that fails once is tried once more, and the
        # tokens that answer are the ones taken out of the new file below
        # (else the new file kept the source's record next to its own).
        _src_tokens = None
        for _attempt in (1, 2):
            try:
                _src_tokens = _read_creator_and_relation(jxl_path)[1]
                break
            except Exception:
                continue                    # both failed: "unread" below
        _cs_why = _codesum_refusal(jxl_path, _src_tokens)
        if _cs_why:
            raise RuntimeError(f"{_cs_why} -- nothing made from it, the file kept as it is")

        if action == "copy":
            if in_place:
                logger.info(f"[{n}/{total}] SKIP (policy copy: already in place) | {jxl_path.name}")
                return (str(jxl_path), "skipped", str(final_path))
            write_path.parent.mkdir(parents=True, exist_ok=True)
            output_dirty = True
            shutil.copy2(str(jxl_path), str(write_path))
            if not _verbatim_copy_verified(jxl_path, write_path):
                raise RuntimeError("the copy is not the source byte for byte (size/MD5), "
                                   "or failed the JXL integrity check")
            logger.info(f"[{n}/{total}] COPY | {jxl_path.name} -> {final_path.name}")
            if existed_before:
                _COPIED_OVER_EXISTING.add(str(jxl_path))
            return (str(jxl_path), "copied", str(final_path))

        # action == "convert"
        write_path.parent.mkdir(parents=True, exist_ok=True)
        output_dirty = True
        skip_icc = None
        _new_codesum = None
        if DERIVATIVE:
            # djxl -> magick (recipe) -> cjxl; returns (converted, size|None)
            converted, size, skip_icc = _derive_pixels(jxl_path, write_path)
        else:
            converted, size = True, None
            # --container=1 UNCONDITIONALLY (inside _recompress_encode): at d=0
            # the gate used to omit it, so a bare-codestream source (any
            # third-party JXL) produced a bare output that the exiftool restamp
            # below refuses to edit — a guaranteed ERROR per file.
            route, skip_icc = _recompress_encode(jxl_path, write_path)
            if route == "blob":
                # A lossy file carrying an ICC blob: any re-encode reads it as
                # LINEAR sRGB and the colours are lost (R1 of the 2026-10-08
                # audit). Never convert it — keep the bytes, exactly like the
                # downgrade/jbrd "copy" policy.
                logger.warning(f"  >Lossy file with an ICC blob: a re-encode would "
                               f"go through linear sRGB and lose the colours — "
                               f"copied verbatim instead | {jxl_path.name}")
                if in_place:
                    try:
                        write_path.unlink()
                    except OSError:
                        pass
                    logger.info(f"[{n}/{total}] SKIP (lossy ICC blob: kept as it is) "
                                f"| {jxl_path.name}")
                    return (str(jxl_path), "skipped", str(final_path))
                shutil.copy2(str(jxl_path), str(write_path))
                if not _verbatim_copy_verified(jxl_path, write_path):
                    raise RuntimeError("the copy is not the source byte for byte "
                                       "(size/MD5), or failed the JXL integrity check")
                logger.info(f"[{n}/{total}] COPY (lossy ICC blob) | {jxl_path.name} "
                            f"-> {final_path.name}")
                if existed_before:
                    _COPIED_OVER_EXISTING.add(str(jxl_path))
                return (str(jxl_path), "copied", str(final_path))

        # Metadata: everything the source JXL carries (EXIF, XMP, the base64 ICC
        # token, jxlphoto-* provenance and multi-page group markers) copied
        # verbatim — then the encoding tag restamped to the NEW d/e, and a
        # v2.18.x CreatorTool ICC moved to the token (_legacy_icc_lines).
        #
        # -api Compress=0: cjxl >= 0.12 carries the source's Exif/XMP across
        # itself, as Brotli-compressed "brob" boxes, and exiftool edits them in
        # that form. IrfanView cannot read brob (README: "Viewer quirks"), so
        # without this the recompressed archive lost its visible EXIF even
        # with the boxes reordered — the encoder's outputs use plain boxes.
        if DERIVATIVE:
            _extra = _derivative_metadata_args(jxl_path, converted, size)
        else:
            # A v2.18.x master keeps its ICC in CreatorTool: the copy moves
            # it to the jxlphoto-iccprofile token and gives CreatorTool back
            # its program name. Cosmetic: when the read fails, the output
            # keeps the old copy (still read everywhere) — nothing is lost,
            # so never an error (kept in R2: no gate reads it; the reads that
            # decide something below raise).
            try:
                _ct, _toks = _read_creator_and_relation(jxl_path)
                _extra = _legacy_icc_lines(_ct, _toks)
            except Exception as _e_ct:
                logger.debug(f"CreatorTool ICC not moved ({_e_ct}) | {jxl_path.name}")
                _extra = []
        if skip_icc is not None and not (DERIVATIVE and converted):
            # The pixels are tagged sRGB; their real profile must reach the
            # XMP the decoder reads (already there for every encoder output;
            # a colour-converted derivative gets the TARGET profile above).
            _extra = _extra + _skip_icc_lines(jxl_path, skip_icc)
        elif not (DERIVATIVE and converted):
            _extra = _extra + _enum_icc_lines(jxl_path, write_path)
        # jxlphoto-origin for a source that has none (ORIGIN_PREFIX).
        _extra = _extra + _origin_marker_lines(jxl_path, src_distance is not None)
        # Round 115 (U-04): the output's own integrity record, from the
        # codestream cjxl just wrote, in place of the source's (the XMP block
        # copy below carries it in: taken out in the same call, `-=`; a
        # derivative's list is rebuilt by _derivative_metadata_args).
        _new_codesum = _codesum_token(write_path)
        if _new_codesum is None:
            raise RuntimeError("the JXL cjxl wrote could not be read back whole for its "
                               "integrity record")
        if not DERIVATIVE:
            _extra = _extra + ["-XMP-dc:Relation-=" + _argfile_safe(t)
                               for t in dict.fromkeys(
                                   CODESUM_PREFIX + v
                                   for v in _codesum_values(_src_tokens or ()))]
            # Its source goes after this (ONLY_MARK). One that is marked keeps it by the
            # block copy, also where that JXL stays: the original is still gone. A copy
            # made for delivery is never a photo's only one.
            _marks = [str(t).strip() for t in _src_tokens or ()]
            if (DELETE_SOURCE and not in_place and _common.ONLY_MARK not in _marks
                    and not any(t.startswith(DERIVED_XMP_PREFIX) for t in _marks)):
                _extra = _extra + ["-XMP-dc:Relation+=" + _common.ONLY_MARK]
        _extra = _extra + ["-XMP-dc:Relation+=" + _new_codesum]
        # jxlphoto-orientation: what the JPEG's orientation was, before this
        # re-encode turned the pixels upright (ORIENTATION_PREFIX).
        _extra = _extra + _orientation_marker_lines(jxl_path)
        # Which toolkit version wrote this output (write-only; see
        # _history_args). A derivative is "derived", a re-encode "converted".
        # final_path, not write_path: the in-place temp is '<uuid>_<stem>.tmp'
        # (no extension left to name the type); only the MIME type is read.
        # The record rides on that entry (v2.24.0); "off" says there is none.
        _record = _next_record(desc, software, history, unrecorded)
        _extra = _extra + _history_args(
            "derived" if DERIVATIVE else "converted", jxl_path, final_path,
            record=_NO_RECORD_SEGMENT if _encode_tag_mode() == "off" else _record,
            codec=_get_cjxl_cmd() or "cjxl")
        # The XMP goes across as one BLOCK first, in a call of its own: a
        # field copy (-xmp:all) carries only what exiftool can WRITE and
        # dropped a namespace it can merely read (SilverFast's IR/iSRD
        # settings). In the SAME call as the edits below, exiftool would
        # write the block and ignore them; and the edit call must not copy
        # -xmp:all on top, or every list it appends to is written twice (#531).
        # A '%' in the source's name is expanded by -tagsfromfile: the output
        # would replace the master with none of its metadata (#550).
        _meta_tmp = tempfile.TemporaryDirectory(prefix="jxlrec_meta_", dir=TEMP_DIR)
        _src = _exiftool_source(jxl_path, _meta_tmp.name)
        _xmp_args = _xmp_block_args(jxl_path, _meta_tmp.name)
        # Round 120 (U-18, B-2a): the source's EXIF goes across as ONE block,
        # AS STORED -- read from its Exif box in Python and written whole
        # (`-Exif<=`, the plan's M7), never through ExifTool's tag copy
        # (-exif:all#), which rewrote rationals (10/2500 -> 1/250), dropped
        # the IFD0 tags it does not know and moved Adobe Camera Raw's IFD0
        # tags 65000+ into the ExifIFD under the camera's own names; in
        # place that copy was the only one. The block holds the byte order
        # and the maker note at its own offset; the PNG route (cjxl wrote no
        # EXIF) gets it the same way.
        try:
            _exif_blob = _source_exif_block(jxl_path)
            # cjxl's own copy of the source's Exif box (plain or brob) goes
            # first, in Python: the block takes its place, and ExifTool
            # refuses every write to a file whose EXIF holds maker notes it
            # cannot parse ("[minor] Maker notes could not be parsed"), an
            # XMP edit too. A source with no EXIF leaves none.
            _drop_exif_boxes(write_path)
        except Exception:
            _meta_tmp.cleanup()
            raise
        # The XMP block is in the file when this runs, so a derivative's
        # dc:Relation reset must be all-`=` lines to replace it
        # (_collapse_list_reset).
        _r2_args = _collapse_list_reset(
            ["-overwrite_original", "-api", "Compress=0",
             # Round 118 (B-2a): no tag ExifTool calls mandatory is invented
             # by the edits below (ColorSpace 65535 came with every copy of a
             # master whose EXIF had none).
             "-api", "NoMandatory=1",
             "-tagsfromfile", _src,
             # The EXIF goes as a block (round 120): nothing of it is copied
             # here by name.
             "-iptc:all"]
            # #623: the re-encode already turned the pixels by the
            # codestream orientation; the copied tag would turn them again.
            + _orientation_reset_args(jxl_path)
            + _restamp_args(desc, software, label=jxl_path.name, history=history,
                            comment=comment, record=_record)
            + _extra
            + [str(write_path)])
        # WHERE the block goes: LAST, always (round 120's check, M-1/M-2).
        # ExifTool lays the Exif box out again at every later write of the
        # file (an XMP edit too: the same tags and values, the pointers
        # moved; measured, 13.59), rebuilds the maker notes it can parse and
        # refuses every write after those it cannot. So the command's own
        # EXIF edits -- #623's orientation reset, a derivative's size, the
        # record's visible Software -- are made on the block itself, raw, in
        # Python (_edited_exif_block: every byte of the source's block stays
        # where it is), and the command runs on a file with no EXIF yet (what
        # it writes there the block replaces). Only a block whose
        # directories cannot be edited, or an EXIF edit _exif_edits_of does
        # not know, goes before the command, as dev21 did: the edits then
        # by ExifTool, on such maker notes the file's error that names
        # --exiftool-ignore-minor (D-8).
        _block_last = True
        _exif_arg = None
        if _exif_blob is not None:
            _edits, _other_exif = _exif_edits_of(_r2_args)
            if _other_exif:
                _block_last = False
                logger.info(f"EXIF edited by ExifTool after the block ({len(_other_exif)} "
                            f"edit(s) not made on the block itself) | {final_path.name}")
            elif _edits:
                try:
                    _exif_blob = _edited_exif_block(_exif_blob, _r2_args,
                                                    _encode_tag_mode(), _record)
                except _common._RawTiffError as _e_blk:
                    _block_last = False
                    logger.info(f"EXIF edited by ExifTool after the block (its "
                                f"directories could not be edited: {_e_blk}) | "
                                f"{final_path.name}")
            _exif_arg = _exif_block_arg(_exif_blob, _meta_tmp.name)

        def _write_block():
            r = _run_exiftool_argfile(
                ["-overwrite_original", "-api", "Compress=0", "-api", "NoMandatory=1",
                 _exif_arg, str(write_path)], timeout=EXIFTOOL_TIMEOUT)
            if r.returncode != 0:
                _meta_tmp.cleanup()
                raise RuntimeError(f"exiftool EXIF block write: {_minor_hint(r, write_path)}")
            return r

        r_xmp = (_run_exiftool_argfile(
            ["-overwrite_original", "-api", "Compress=0"] + _xmp_args + [str(write_path)],
            timeout=EXIFTOOL_TIMEOUT) if _xmp_args else None)
        if r_xmp is not None and r_xmp.returncode != 0:
            _meta_tmp.cleanup()
            raise RuntimeError(f"exiftool XMP copy: {_minor_hint(r_xmp, write_path)}")
        r_exif = None
        if _exif_arg is not None and not _block_last:
            r_exif = _write_block()
        r2 = _run_exiftool_argfile(_r2_args, timeout=EXIFTOOL_TIMEOUT)
        if r2.returncode != 0:
            _meta_tmp.cleanup()
            # A failed metadata copy is an ERROR, not a warning: the output
            # would silently miss the ICC/EXIF this whole tool exists to keep.
            raise RuntimeError(f"exiftool metadata copy: {_minor_hint(r2, write_path)}")
        _twice = _doubled_xmp(r2, jxl_path, write_path)
        if _twice:
            _why = _doubled_xmp_problem(jxl_path)
            if not _why and _exif_arg is not None and not _block_last:
                _why = "its EXIF cannot be written after the marks"
            if _why:
                _meta_tmp.cleanup()
                raise RuntimeError(f"ExifTool edits no XMP that names a property twice, so "
                                   f"the new file would have no marks: {_why}")
            # The same command with -m: ExifTool then keeps one of the two (the
            # same value) and edits the rest as in any other packet. The file
            # holds no EXIF yet, so -m passes over nothing else (a maker note
            # goes in with the block, last).
            logger.info(f"XMP names a property twice with the same value ({_twice}): kept "
                        f"once | {final_path.name}")
            r2 = _run_exiftool_argfile(["-m"] + _r2_args, timeout=EXIFTOOL_TIMEOUT)
            if r2.returncode != 0:
                _meta_tmp.cleanup()
                raise RuntimeError(f"exiftool metadata copy: {_minor_hint(r2, write_path)}")
        if _exif_arg is not None and _block_last:
            r_exif = _write_block()
        _meta_tmp.cleanup()
        _note_unchecked_maker_note((r_xmp, r_exif, r2), write_path, final_path.name)

        # exiftool re-appends its metadata boxes AFTER the codestream, which
        # hides the Exif/XMP from viewers that only scan the boxes before it
        # (IrfanView — named in the README as supported). Reorder BEFORE the
        # integrity check so the verified bytes are the final on-disk bytes.
        # The source's other boxes come back first (decision #23): cjxl kept
        # only the Exif and the XMP, and another program's box was gone in
        # silence. A derivative takes none (a WARNING per box left out).
        _carry_source_boxes(jxl_path, write_path, DERIVATIVE)
        reorder_jxl_boxes(write_path)
        if not _verify_jxl_integrity(write_path):
            raise RuntimeError("output failed the JXL integrity check")

        status = "ok"
        if KEEP_SMALLER:
            # Only the size comparison may fail quietly (the re-encode then
            # stays, verified above). The copy and its check are the file's
            # error like any other step (A-043): a copy that failed half-way
            # used to be swallowed here, and the truncated file was counted
            # OK — then "up to date" on every later run.
            try:
                _not_smaller = write_path.stat().st_size >= jxl_path.stat().st_size
            except OSError:
                _not_smaller = False
            if _not_smaller:
                # The re-encode LOST to the existing compression: keep the
                # source bytes instead (zero generation loss, smaller file).
                if in_place:
                    # Nothing to replace: the original is already the best
                    # file. Drop the re-encode and report a skip.
                    try:
                        write_path.unlink()
                    except OSError:
                        pass
                    logger.info(f"[{n}/{total}] SKIP (not smaller, original kept) | {jxl_path.name}")
                    return (str(jxl_path), "skipped", str(final_path))
                shutil.copy2(str(jxl_path), str(write_path))
                # Size + MD5 against the source, and the integrity walk for a
                # container (#755: a bare codestream copied as it is has no
                # boxes to walk).
                if not _verbatim_copy_verified(jxl_path, write_path):
                    raise RuntimeError("the kept-smaller copy is not the source byte "
                                       "for byte (size/MD5), or failed the JXL "
                                       "integrity check")
                status = "copied"
                logger.info(f"[{n}/{total}] COPY (not smaller) | {jxl_path.name}")

        # Explorer thumbnail (EXPLORER_THUMBNAIL), made from this output —
        # only after the keep-smaller decision, so its ~90 KB never decides
        # it. The source's never reaches it: the metadata copy above does not
        # carry the box (a verbatim copy keeps the source's, still valid).
        if status == "ok" and _explorer_thumbnail_wanted(CJXL_DISTANCE == 0):
            _mt = getattr(_MEMORY_THUMB, "jpeg", None)
            _MEMORY_THUMB.jpeg = None
            _jpeg = _mt[1] if _mt and _mt[0] == str(jxl_path) else None
            with tempfile.TemporaryDirectory(prefix="jxlrec_thumb_", dir=TEMP_DIR) as _ttmp:
                if (_add_explorer_thumbnail(write_path, _ttmp, jpeg=_jpeg) == "written"
                        and not _verify_jxl_integrity(write_path)):
                    raise RuntimeError("output failed the JXL integrity check after "
                                       "the Explorer thumbnail was added")

        # Round 115: after its last mutation (box reorder, thumbnail), the new
        # file names its own codestream; a record that did not land, or a
        # codestream that changed, is this file's error.
        if status == "ok":
            _cs_own = _own_codesum_problem(write_path)
            if _cs_own:
                raise RuntimeError(_cs_own)
            # Round 123 (the checker's M-1): a re-encode holds its source's
            # tag box as it was and the mark that names it; a derivative
            # holds neither. Otherwise the file's error: nothing is replaced
            # or deleted on the strength of it.
            _tb_why = (_tagbox_carry_problem(jxl_path, write_path, DERIVATIVE)
                       or _tagbox_mark_problem(write_path))
            if _tb_why:
                raise RuntimeError(f"the tag box: {_tb_why}")
            # Round 117 (U-29): what the new file carries of its source, tag
            # by tag: one INFO line. Round 124 (D-5): an unexpected
            # difference raises (_MetadataMismatch, the file's error: nothing
            # replaced or deleted); one the route reports holds the source
            # (_replace_in_place, _release_group, _gate_cheap_checks).
            _metadata_check(jxl_path, write_path,
                            "jxl->jxl:derived" if DERIVATIVE else "jxl->jxl",
                            name=final_path.name)

        if status == "ok" and _verify_wanted(in_place):
            ok, detail = _verify_roundtrip_jxl(jxl_path, write_path,
                                               src_distance, CJXL_DISTANCE)
            if not ok:
                raise _common._NPFailure(NP_PIXELS, f"round-trip verification failed: "
                                                    f"{detail}")
            logger.debug(f" >Round-trip verified ({detail})")

        overwritten = existed_before and not in_place
        if DERIVATIVE and status == "ok":
            label = f"DERIVE ({_DERIVED_LABEL})"
        else:
            label = ("RECOMPRESS" if status == "ok" else "COPY")
        logger.info(f"[{n}/{total}] {label} | {jxl_path.name} -> {final_path.name}")
        if overwritten and status == "copied":
            _COPIED_OVER_EXISTING.add(str(jxl_path))
        return (str(jxl_path), "overwrite" if overwritten and status == "ok" else status,
                str(final_path))

    except subprocess.TimeoutExpired as e:
        if output_dirty:
            _delete_partial_if_written(write_path, final_path, _pre_identity)
        _error_details[str(jxl_path)] = _timeout_detail(e)
        logger.error(f"[{n}/{total}] TIMEOUT | {jxl_path.name} | {_timeout_detail(e)}")
        return (str(jxl_path), "error", str(final_path))
    except Exception as e:
        if output_dirty:
            _delete_partial_if_written(write_path, final_path, _pre_identity)
        # A bare MemoryError has an empty message: record its type instead,
        # or the log line is blank and the end-of-run memory hint misses it.
        detail = str(e) or type(e).__name__
        _error_details[str(jxl_path)] = detail
        logger.error(f"[{n}/{total}] ERROR | {jxl_path.name} | {detail}")
        # Round 127 fix pass 2 (B1): the list's class where it was raised.
        _common._note_failure_class(_G, jxl_path, e, output=final_path)
        _abort_if_disk_full(write_path.parent if write_path is not None else jxl_path.parent,
                            _disk_full_need(jxl_path))
        return (str(jxl_path), "error", str(final_path))


@_holds_staging
def process_group(items, workers: int):
    """Convert/copy all planned items in parallel, promote out of staging (or
    replace in place), then run the delete gate. `items` is a list of dicts
    with keys: src, final, write, action, in_place, desc, software, src_d.
    Returns (results, promoted) — results: {src: (status, final)},
    promoted: set of src strs whose output reached its final path THIS run.
    """
    results = {}
    promoted = set()
    staging_used = TEMP2_DIR is not None

    def _submit(ex, it):
        _record_source_identity(it["src"])      # X2: before anything reads it
        return ex.submit(convert_one, it["src"], it["write"], it["final"],
                         it["action"], it["in_place"], it["desc"],
                         it["software"], it["src_d"],
                         history=it.get("history", ""), comment=it.get("comment", ""),
                         unrecorded=it.get("unrecorded", 0))

    # In-place multi-page documents (jxlphoto-mpg) are replaced
    # all-or-nothing. Only their pages wait for the group: every other in-place
    # file is replaced the moment it settles, exactly as before — deferring
    # EVERY file to the end of the run kept every verified re-encode on disk at
    # once (a whole tree's worth of .tmp files, the disk-full abort far closer),
    # and a Ctrl+C or crash threw all of that work away and left the temps
    # behind (round 43). The markers are read once, batched, up front.
    _in_place_items = [it for it in items if it["in_place"]]
    _group_of = {}          # id(item) -> (folder, mpg id)
    _group_members = {}     # (folder, mpg id) -> [items]
    if len(_in_place_items) >= 2:
        _mpg_of, _complete = _read_mpg_markers([it["src"] for it in _in_place_items])
        if not _complete:
            # A-085: read once more here and failed — nothing tells which
            # in-place page belongs with which: none of them is converted
            # (main's _hold_incomplete_in_place_groups does the same when
            # its own read fails).
            logger.error(f"Group markers could not be read for: {_named_unanswered()} — "
                         f"the in-place files of this run were NOT replaced (fail closed); "
                         f"run again once ExifTool can read them")
            _held_ids = {id(it) for it in _in_place_items}
            for it in _in_place_items:
                results[str(it["src"])] = ("error", str(it["final"]))
                _error_details[str(it["src"])] = _MPG_UNREAD_IN_PLACE
                logger.error(f" ERROR | {it['src'].name} | {_MPG_UNREAD_IN_PLACE}")
            items = [it for it in items if id(it) not in _held_ids]
            _in_place_items = []
            _mpg_of = {}
        for it in _in_place_items:
            g = _mpg_of.get(str(it["src"]))
            if g:
                # Same (folder, id) keying as the delete gate: two copies of
                # one split in different folders are different documents.
                key = (str(it["src"].parent), g)
                _group_of[id(it)] = key
                _group_members.setdefault(key, []).append(it)
    # A "group" with one page in this run has no sibling to hold together.
    for _key in [k for k, m in _group_members.items() if len(m) < 2]:
        for _it in _group_members.pop(_key):
            _group_of.pop(id(_it), None)
    _group_ready = {}       # key -> [items converted and verified, waiting]
    _group_settled = {}     # key -> how many members have settled (any status)

    def _replace_in_place(it, final_path):
        """Swap the verified re-encode over the source, atomically.

        Same volume: an atomic os.replace. Staging: a temp file in the
        DESTINATION folder first — in place, the destination IS the only copy,
        and a cross-volume shutil.move onto it is not atomic. A single file is
        replaced the moment it settles; a page of a multi-page group only once
        the whole group has (see _settle_in_place).

        Atomic is not the same as safe: a source rewritten by another process
        while it was being re-encoded (an export, a second run) would be
        replaced by the re-encode of its OLD version. The source must still be
        the file this run recorded before reading it; otherwise the re-encode
        is discarded and the new version stays.
        """
        src_str = str(it["src"])
        if _source_changed_since_read(it["src"]):
            _discard_in_place_temp(it)
            results[src_str] = ("error", str(final_path))
            _error_details[src_str] = _CHANGED_IN_PLACE
            logger.error(f"  REPLACE REFUSED, source kept | {final_path.name} | "
                         f"{_CHANGED_IN_PLACE}")
            _note_not_perfect(final_path, NP_SAFETY, f"  REPLACE REFUSED, source kept | {final_path.name} | "
                         f"{_CHANGED_IN_PLACE}", action="original kept")
            return
        if _origin_unread_of(it["src"]):
            # rc8 (W3 in place, the review of rc8's fixes): replacing the
            # source is deleting it — its re-encode has no jxlphoto-origin,
            # and only this file can give it one.
            _discard_in_place_temp(it)
            results[src_str] = ("error", str(final_path))
            _error_details[src_str] = _ORIGIN_UNREAD_IN_PLACE
            logger.error(f"  REPLACE REFUSED, source kept | {final_path.name} | "
                         f"{_ORIGIN_UNREAD_IN_PLACE}")
            _note_not_perfect(final_path, NP_SAFETY, f"  REPLACE REFUSED, source kept | {final_path.name} | "
                         f"{_ORIGIN_UNREAD_IN_PLACE}", action="original kept")
            return
        # Round 124 (D-5): replacing the source is deleting it -- a re-encode
        # that left out what jxl->jxl cannot carry never takes its place (a
        # WARNING, the reported verdict; not an error).
        _meta_why = _metadata_keep_reason(it["src"])
        if _meta_why:
            _discard_in_place_temp(it)
            results[src_str] = ("skipped", str(final_path))
            logger.warning(f"  REPLACE HELD, source kept | {final_path.name} | the "
                           f"re-encode leaves metadata out: {_meta_why}")
            _note_not_perfect(final_path, NP_SAFETY, f"  REPLACE HELD, source kept | {final_path.name} | the "
                           f"re-encode leaves metadata out: {_meta_why}", action="original kept")
            return
        # Round 115: what replaces the only copy names its own codestream.
        _cs_own = _own_codesum_problem(it["write"])
        # Round 123 (the checker's M-1): and holds its tag box and mark.
        if not _cs_own:
            _cs_own = _tagbox_carry_problem(it["src"], it["write"])
            _cs_own = _cs_own or _tagbox_mark_problem(it["write"])
            _cs_own = _cs_own and f"the tag box: {_cs_own}"
        if _cs_own:
            _discard_in_place_temp(it)
            results[src_str] = ("error", str(final_path))
            _error_details[src_str] = _cs_own
            logger.error(f"  REPLACE REFUSED, source kept | {final_path.name} | {_cs_own}")
            _note_not_perfect(final_path, NP_SAFETY, f"  REPLACE REFUSED, source kept | {final_path.name} | {_cs_own}", action="original kept")
            return

        def _refuse_not_flushed(new):
            """#1115: said like the other refusals; `new` is removed."""
            try:
                new.unlink()
            except OSError:
                pass
            results[src_str] = ("error", str(final_path))
            _error_details[src_str] = _NOT_FLUSHED_IN_PLACE
            _said = (f"  REPLACE REFUSED, source kept | {final_path.name} | "
                     f"{_NOT_FLUSHED_IN_PLACE}")
            logger.error(_said)
            _note_not_perfect(final_path, NP_SAFETY, _said, action="original kept")

        if not staging_used and not _flush_to_disk(it["write"]):
            _refuse_not_flushed(it["write"])
            return
        if staging_used:
            # Same .tmp rule as the in-place write temps: if the promotion
            # fails the temp stays behind (deliberately, see below) and must
            # not be adoptable as a NEW input.
            dest_tmp = (final_path.parent
                        / f"{uuid.uuid4().hex}_{final_path.stem}.tmp")
            # #572: the copy out of staging is checked BEFORE it replaces the
            # only copy — a cross-volume move that damages bytes without an
            # error (antivirus, a flaky USB bridge) used to be caught only
            # after the original was gone.
            try:
                _staged_size = it["write"].stat().st_size
                _staged_md5 = md5_of_file(it["write"])
            except OSError as e:
                logger.error(f"  REPLACE FAILED, original kept | "
                             f"{final_path.name} | staged re-encode unreadable: {e}")
                results[src_str] = ("error", str(final_path))
                return
            try:
                shutil.move(str(it["write"]), str(dest_tmp))
            except OSError as e:
                logger.error(f"  REPLACE FAILED, original kept | "
                             f"{final_path.name} | {e}")
                try:
                    dest_tmp.unlink(missing_ok=True)
                except OSError:
                    pass
                moved = False
            else:
                try:
                    _copy_ok = (dest_tmp.stat().st_size == _staged_size
                                and md5_of_file(dest_tmp) == _staged_md5
                                and _verify_jxl_integrity(dest_tmp))
                except OSError:
                    _copy_ok = False
                if not _copy_ok:
                    logger.error(f"  REPLACE REFUSED, original kept | {final_path.name} | "
                                 f"the copy out of staging is not the verified "
                                 f"re-encode (size/MD5/integrity)")
                    _note_not_perfect(final_path, NP_SAFETY, f"  REPLACE REFUSED, original kept | {final_path.name} | "
                                 f"the copy out of staging is not the verified "
                                 f"re-encode (size/MD5/integrity)", action="original kept")
                    try:
                        dest_tmp.unlink()
                    except OSError:
                        pass
                    results[src_str] = ("error", str(final_path))
                    return
                if not _flush_to_disk(dest_tmp):
                    _refuse_not_flushed(dest_tmp)
                    return
                try:
                    os.replace(str(dest_tmp), str(final_path))
                    moved = True
                except OSError as e:
                    # The complete new file survives as dest_tmp; the original
                    # is untouched. Leave the temp file in place (deleting it
                    # would destroy the only good copy) and say where it is.
                    logger.error(f"  REPLACE FAILED, original kept; the "
                                 f"complete re-encode is at {dest_tmp} "
                                 f"(rename it over the original once the "
                                 f"problem is fixed — a run that writes "
                                 f"{final_path.name} removes it once it is "
                                 f"older than {_STAGING_MIN_AGE_SECONDS} s) | "
                                 f"{final_path.name} | {e}")
                    moved = False
        else:
            try:
                os.replace(str(it["write"]), str(final_path))
                moved = True
            except OSError as e:
                logger.error(f"  REPLACE FAILED, original kept | {final_path.name} | {e}")
                # Same cleanup as above: the original is intact, the temp is
                # worthless bytecode next to it (and .tmp-named now, but do not
                # leave it to rot).
                try:
                    it["write"].unlink()
                except OSError:
                    pass
                moved = False
        if not moved:
            results[src_str] = ("error", str(final_path))
            # F3-3-06: the end-of-run list said only "error" for these.
            _error_details.setdefault(src_str, _REPLACE_FAILED_DETAIL)
            return
        if not _verify_jxl_integrity(final_path):
            logger.error(f"  Replaced file failed the final integrity check | {final_path.name}")
            results[src_str] = ("error", str(final_path))
            _error_details.setdefault(src_str, "the replaced file failed the final "
                                               "integrity check")
            return
        promoted.add(src_str)
        logger.info(f" REPLACED (in place) | {final_path.name}")

    def _release_group(key):
        """Every page of the group has settled: replace them all, or — when any
        page did not convert (failed, refused, kept) — none of them. The same
        all-or-nothing rule _delete_gate applies to deletion. (A policy skip
        never reaches process_group; main's _hold_incomplete_in_place_groups
        demotes its runnable siblings first.)"""
        members = _group_members[key]
        ready = _group_ready.pop(key, [])
        if len(ready) < len(members):
            # A sibling whose re-encode was only not smaller (KEEP_SMALLER, a
            # "skipped" in place) did not fail: say so, and how to replace the
            # group (the targeted review's O5 — "did not convert" read as an
            # error, and every run redoes these encodes).
            _ready_ids = {id(it) for it in ready}
            _held_by = [results.get(str(m["src"]), (None,))[0]
                        for m in members if id(m) not in _ready_ids]
            if _held_by and all(s == "skipped" for s in _held_by):
                # A "skipped" in place is keep-smaller or a policy that keeps
                # the page as it is (a scan's copy policy, a lossy ICC blob):
                # neither is a failure (the rc7 review's N5).
                _reason = (f"{len(_held_by)} sibling page(s) of the same multi-page "
                           f"document stayed as they are this run (no smaller after "
                           f"the re-encode — keep-smaller —, or kept as they are by a "
                           f"policy) — no page of the group was replaced; "
                           f"--no-keep-smaller replaces a group keep-smaller held")
            else:
                _reason = ("a sibling page of the same multi-page document did not "
                           "convert this run — no page of the group was replaced")
            for it in ready:
                try:
                    it["write"].unlink()
                except OSError:
                    pass
                results[str(it["src"])] = ("skipped", str(it["final"]))
                logger.warning(f" GROUP HELD IN PLACE | {it['src'].name} | {_reason}")
                _note_not_perfect(it['src'], NP_SAFETY, f" GROUP HELD IN PLACE | {it['src'].name} | {_reason}", action="original kept")
            return
        # Round 124 (D-5): a page whose re-encode left metadata out holds the
        # whole group (all or nothing, as a page that did not convert).
        _meta_held = [(it, _metadata_keep_reason(it["src"])) for it in ready]
        _meta_held = [(it, why) for it, why in _meta_held if why]
        if _meta_held:
            _first, _why = _meta_held[0]
            for it in ready:
                _discard_in_place_temp(it)
                results[str(it["src"])] = ("skipped", str(it["final"]))
                logger.warning(
                    f" GROUP HELD IN PLACE | {it['src'].name} | the re-encode of "
                    f"{_first['src'].name} leaves metadata out ({_why}) — no page of "
                    f"the group was replaced")
                _note_not_perfect(it['src'], NP_SAFETY, f" GROUP HELD IN PLACE | {it['src'].name} | the re-encode of "
                    f"{_first['src'].name} leaves metadata out ({_why}) — no page of "
                    f"the group was replaced", action="original kept")
            return
        # Every page must still be the file this run read BEFORE the first
        # one is replaced: _replace_in_place would refuse only the changed
        # page, after its siblings were already swapped — one document, two
        # versions.
        changed = {id(it) for it in ready if _source_changed_since_read(it["src"])}
        if changed:
            for it in ready:
                _discard_in_place_temp(it)
                src_str = str(it["src"])
                if id(it) in changed:
                    results[src_str] = ("error", str(it["final"]))
                    _error_details[src_str] = _CHANGED_IN_PLACE
                    logger.error(f"  REPLACE REFUSED, source kept | "
                                 f"{it['src'].name} | {_CHANGED_IN_PLACE}")
                    _note_not_perfect(it['src'], NP_SAFETY, f"  REPLACE REFUSED, source kept | "
                                 f"{it['src'].name} | {_CHANGED_IN_PLACE}", action="original kept")
                else:
                    results[src_str] = ("skipped", str(it["final"]))
                    logger.warning(
                        f" GROUP HELD IN PLACE | {it['src'].name} | a sibling page "
                        f"of the same multi-page document changed during the run "
                        f"— no page of the group was replaced")
                    _note_not_perfect(it['src'], NP_SAFETY, f" GROUP HELD IN PLACE | {it['src'].name} | a sibling page "
                        f"of the same multi-page document changed during the run "
                        f"— no page of the group was replaced", action="original kept")
            return
        try:
            _swap_group_in_place(ready)
        except Exception as e:
            # Runs in THIS thread, outside convert_one's own try: an
            # unexpected failure must settle the items, not kill the run.
            for it in ready:
                results[str(it["src"])] = ("error", str(it["final"]))
                _error_details[str(it["src"])] = f"promotion failed: {e}"
                logger.error(f"  PROMOTION FAILED | {it['src'].name} | {e}")

    def _swap_group_in_place(ready):
        """Replace every page of a group, or none (rc8, Fable's W2: a page that
        could not be swapped — open in a viewer, a failed copy out of staging
        — left its siblings replaced, one document in two generations, and
        every later run held it that way).
        1) Each verified re-encode into its destination folder (#572's check
           for a copy out of staging: size, MD5, integrity) — nothing replaced.
        2) Right before the swap, every page must still be the file this run
           read (#559) and its marks must have been read (#753), and every
           re-encode must be on the disk (#1115): else the group is held.
        3) Page by page, with Ctrl+C held (_run_with_ctrl_c_held): the original
           keeps a second name, <name>.<id>.jxlphoto-swap — a hard link, so
           the page's own name never goes missing (a rename where a volume
           has no hard links) —, and the re-encode takes the page's name. Any
           failure, of any kind, puts every original back.
        4) The second names are removed. A run killed in step 3 leaves one:
           the next run removes it when it is a second name of the same file
           and names it otherwise (_sweep_swap_leftovers; the review of rc8's
           fixes, M1)."""
        prepared = []           # (it, final, the new file in the destination folder)

        def _drop_prepared():
            for it2, _f2, new2 in prepared:
                if new2 != it2["write"]:
                    try:
                        new2.unlink()
                    except OSError:
                        pass

        def _held(failed):
            """failed: {source path: why}; the others are held with it."""
            _drop_prepared()
            why_all = "; ".join(sorted(set(failed.values())))
            for it2 in ready:
                _discard_in_place_temp(it2)
                s2 = str(it2["src"])
                if s2 in failed:
                    results[s2] = ("error", str(it2["final"]))
                    _error_details[s2] = failed[s2]
                    logger.error(f"  REPLACE FAILED, group kept | {it2['src'].name} | "
                                 f"{failed[s2]}")
                else:
                    results[s2] = ("skipped", str(it2["final"]))
                    logger.warning(f" GROUP HELD IN PLACE | {it2['src'].name} | a sibling "
                                   f"page of the same multi-page document could not be "
                                   f"replaced ({why_all}) — no page of the group was "
                                   f"replaced")
                    _note_not_perfect(it2['src'], NP_SAFETY, f" GROUP HELD IN PLACE | {it2['src'].name} | a sibling "
                                   f"page of the same multi-page document could not be "
                                   f"replaced ({why_all}) — no page of the group was "
                                   f"replaced", action="original kept")

        # 1) Every re-encode in its destination folder, verified.
        for it in ready:
            final = Path(str(it["final"]))
            new = Path(str(it["write"]))
            if new.parent == final.parent:
                prepared.append((it, final, new))
                if not _verify_jxl_integrity(new):
                    _held({str(it["src"]): "the re-encode failed its integrity check"})
                    return
                continue
            # Same .tmp rule as the in-place write temps: a temp left behind
            # must not be adoptable as a NEW input.
            dest = final.parent / f"{uuid.uuid4().hex}_{final.stem}.tmp"
            try:
                size, md5 = new.stat().st_size, md5_of_file(new)
                shutil.move(str(new), str(dest))
                ok = (dest.stat().st_size == size and md5_of_file(dest) == md5
                      and _verify_jxl_integrity(dest))
            except OSError:
                ok = False
            prepared.append((it, final, dest))
            if not ok:
                _held({str(it["src"]): "the copy out of staging is not the verified "
                                       "re-encode (size/MD5/integrity)"})
                return

        # 2) Still the files this run read, and their marks read.
        failed = {}
        for it, _final, _new in prepared:
            if _source_changed_since_read(it["src"]):
                failed[str(it["src"])] = _CHANGED_IN_PLACE
            elif _origin_unread_of(it["src"]):
                failed[str(it["src"])] = _ORIGIN_UNREAD_IN_PLACE
            else:
                # Round 115: each page that replaces its only copy names its
                # own codestream.
                _cs_own = _own_codesum_problem(_new)
                # Round 125 (m3 of the whole-series review): and holds its
                # source's tag box and the box's mark, read again here as
                # _replace_in_place does for one file -- a group waits for
                # all its pages, the longest window after convert_one's check.
                if not _cs_own:
                    _cs_own = _tagbox_carry_problem(it["src"], _new)
                    _cs_own = _cs_own or _tagbox_mark_problem(_new)
                    _cs_own = _cs_own and f"the tag box: {_cs_own}"
                if _cs_own:
                    failed[str(it["src"])] = _cs_own
                elif not _flush_to_disk(_new):
                    # #1115: every page, before the first one is swapped.
                    failed[str(it["src"])] = _NOT_FLUSHED_IN_PLACE
        if failed:
            _held(failed)
            return

        # 3) Page by page, Ctrl+C held: the original keeps a second name.
        baks = [final.with_name(f"{final.name}.{uuid.uuid4().hex[:8]}.jxlphoto-swap")
                for _it, final, _new in prepared]
        logger.info(f"  In-place swap of a {len(prepared)}-page document: until every "
                    f"page is replaced, each original keeps a second name "
                    f"({', '.join(b.name for b in baks)})")
        swapped = []            # (final, its original's second name)
        state = {"failed": None}

        def _put_back():
            for f2, b2 in reversed(swapped):
                try:
                    os.replace(str(b2), str(f2))       # the original back, over the new one
                except OSError as e2:
                    logger.error(f"  The original of {f2.name} is {b2.name}: rename it "
                                 f"back over {f2.name} ({e2})")
            swapped.clear()

        def _swap_all():
            try:
                for (it, final, new), bak in zip(prepared, baks):
                    try:
                        os.link(str(final), str(bak))
                        linked = True
                    except OSError:
                        try:
                            os.replace(str(final), str(bak))   # no hard links here
                        except OSError as e:
                            state["failed"] = (it, str(e))
                            return
                        linked = False
                    try:
                        os.replace(str(new), str(final))
                    except OSError as e:
                        if linked:
                            try:
                                os.unlink(str(bak))
                            except OSError as e2:
                                logger.warning(f"  {bak.name} is a second name of {final.name} "
                                               f"(the same file): the next run removes it "
                                               f"({e2})")
                        else:
                            try:
                                os.replace(str(bak), str(final))
                            except OSError as e2:
                                logger.error(f"  The original of {final.name} is {bak.name}: "
                                             f"rename it back ({e2})")
                        state["failed"] = (it, str(e))
                        return
                    swapped.append((final, bak))
                    if not _verify_jxl_integrity(final):
                        state["failed"] = (it, "the replaced file failed the final "
                                               "integrity check")
                        return
            except BaseException:
                _put_back()
                raise

        def _swap_and_settle():
            # Everything up to the group's last line runs in the hold: a press
            # handed on afterwards finds the group settled either way.
            _swap_all()
            if state["failed"] is not None:
                _put_back()
                it_f, why = state["failed"]
                _held({str(it_f["src"]): why})
                return
            # 4) The second names removed; the staged re-encodes went with the move.
            for _f2, b2 in swapped:
                try:
                    b2.unlink()
                except OSError as e:
                    logger.warning(f"  Could not remove {b2.name}, the old page's second "
                                   f"name (the new one is in place; the next run removes "
                                   f"it): {e}")
            for it, final, _new in prepared:
                promoted.add(str(it["src"]))
                logger.info(f" REPLACED (in place) | {final.name}")

        _run_with_ctrl_c_held(
            _swap_and_settle, on_deferred=lambda: logger.warning(
                "  Ctrl+C waited until this document's pages were all replaced"))

    def _settle_in_place(it, converted: bool) -> None:
        """Called once per settled in-place item (converted or not). A single
        file is replaced now; a group page waits until its last sibling."""
        key = _group_of.get(id(it))
        if key is None:
            if converted:
                _replace_in_place(it, Path(str(it["final"])))
            return
        if converted:
            _group_ready.setdefault(key, []).append(it)
        _group_settled[key] = _group_settled.get(key, 0) + 1
        if _group_settled[key] == len(_group_members[key]):
            _release_group(key)

    try:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futures = {_submit(ex, it): it for it in items}
            for fut in _as_completed(futures):
                it = futures[fut]
                # One crashing future must not take the whole batch down: record
                # the item as an error and keep settling the rest.
                try:
                    src_str, status, final_str = fut.result()
                except Exception as e:
                    src_str, final_str = str(it["src"]), str(it["final"])
                    status = "error"
                    _detail = str(e) or type(e).__name__
                    _error_details[src_str] = f"worker crashed: {_detail}"
                    logger.error(f"  WORKER CRASHED | {it['src'].name} | {_detail}")
                results[src_str] = (status, final_str)
                if status not in ("ok", "overwrite", "copied"):
                    if it["in_place"]:
                        # A page that did not convert still SETTLES: its group
                        # must learn it, or its siblings would wait forever.
                        _settle_in_place(it, converted=False)
                    continue
                try:
                    final_path = Path(final_str)
                    if it["write"] == final_path:
                        # No staging and not in place: written directly at the final path.
                        promoted.add(src_str)
                        _note_promoted(src_str, final_path)
                        continue
                    if not it["in_place"] and it["write"].parent == final_path.parent:
                        # Beside-the-final uuid temp (no staging): same volume, so
                        # os.replace is atomic and overwrites an existing output.
                        # (_promote_from_staging, the staging route, renames the
                        # file into a temp in the destination folder, or on another
                        # volume copies it and compares the copy, and only then puts
                        # it over the final name; the staged file goes last.)
                        try:
                            _swap_into_place(it["write"], final_path)
                            moved = True
                        except RuntimeError as e:
                            # #615: the final path is not what this run planned.
                            logger.error(f"  REPLACE REFUSED | {final_path.name} | {e}")
                            _note_not_perfect(final_path, NP_SAFETY, f"  REPLACE REFUSED | {final_path.name} | {e}", action="original kept")
                            _error_details[src_str] = str(e)
                            try:
                                it["write"].unlink()
                            except OSError:
                                pass
                            moved = False
                        except OSError as e:
                            logger.error(f"  REPLACE FAILED | {final_path.name} | {e}")
                            # Remove the temp: the source is untouched (a failed
                            # replace never destroys it), so leaving the verified
                            # re-encode behind would only add a beside-final
                            # orphan no sweep ever looks at. The next run
                            # re-creates it.
                            try:
                                it["write"].unlink()
                            except OSError:
                                pass
                            moved = False
                        if not moved:
                            results[src_str] = ("error", final_str)
                            _error_details.setdefault(src_str, _REPLACE_FAILED_DETAIL)
                            continue
                        promoted.add(src_str)
                        _note_promoted(src_str, final_path)
                        continue
                    if it["in_place"]:
                        # Converted and verified by convert_one: replaced now,
                        # or — a page of a multi-page group — once the whole
                        # group has settled.
                        _settle_in_place(it, converted=True)
                        continue
                    _why = _output_changed_since_planned(final_path)
                    if _why:
                        results[src_str] = ("error", final_str)
                        _error_details[src_str] = (f"REFUSED to write {final_path.name}: "
                                                   f"{_why}")
                        logger.error(f"  REFUSED, kept in staging | {it['write'].name} -> "
                                     f"{final_path} | {_why}")
                        continue
                    moved = _promote_from_staging(it["write"], final_path,
                                                  _output_changed_since_planned)
                    if not moved:
                        results[src_str] = ("error", final_str)
                        continue
                    promoted.add(src_str)
                    _note_promoted(src_str, final_path)
                except Exception as e:
                    # The promotion block above runs in THIS thread, outside
                    # convert_one's own try: an unexpected failure here used to
                    # kill the whole run. Settle this item as an error instead.
                    results[src_str] = ("error", final_str)
                    _error_details[src_str] = f"promotion failed: {e}"
                    logger.error(f"  PROMOTION FAILED | {it['src'].name} | {e}")
    finally:
        # Interrupted (Ctrl+C) or crashed with group pages still waiting: their
        # originals are intact, so the verified temps are only orphans now —
        # .tmp-named, never adopted as input, but never swept either. Remove
        # them. A normal run leaves nothing here (every group was released).
        for _waiting in _group_ready.values():
            for it in _waiting:
                try:
                    it["write"].unlink()
                except OSError:
                    pass
        _group_ready.clear()

    return results, promoted


def _read_mpg_markers(paths: list):
    """({path str: group id | None}, complete) for the multi-page group marker
    (jxlphoto-mpg:<id>) carried in XMP-dc:Relation.

    One batched exiftool pass for the whole run — per-file spawns were
    minutes on a library. `complete` is False when any batch could not be
    read: the delete gate then treats EVERY source as unverifiable (nothing
    is deleted), because an unreadable page cannot be linked to its group —
    and a page wrongly treated as a lone standalone could be deleted while
    the siblings that complete its document are kept.
    """
    mpg = {str(p): None for p in paths}
    index = {os.path.normcase(str(p)): str(p) for p in paths}
    complete = True
    answered = set()
    # Which files got no answer (R3-S1, 2.31.1-dev11): the in-place hold and
    # the delete gate name them; the hold keeps only what they leave unproven.
    # Filled by THIS read (the state of the last one).
    _MPG_UNANSWERED.clear()

    def on_data(chunk, r, data):
        for entry in data:
            src = entry.get("SourceFile")
            # An Error entry (an XMP ExifTool could not parse too, R2) is no
            # answer; a file with no entry is not either (on_done).
            if src is None or entry.get("Error"):
                continue
            answered.add(os.path.normcase(str(Path(src))))
            rel = entry.get("Relation")
            if rel is None:
                continue
            values = rel if isinstance(rel, list) else [str(rel)]
            for token in values:
                token = str(token).strip()
                if token.startswith(MULTIPAGE_XMP_MARKER):
                    key = os.path.normcase(str(Path(src)))
                    if key in index:
                        mpg[index[key]] = token[len(MULTIPAGE_XMP_MARKER):]
                    break

    def unread(chunk, _why):
        nonlocal complete
        complete = False
        _MPG_UNANSWERED.update(os.path.normcase(str(p)) for p in chunk)

    def on_done(chunk):
        nonlocal complete
        for p in chunk:
            if os.path.normcase(str(p)) not in answered:
                complete = False
                _MPG_UNANSWERED.add(os.path.normcase(str(p)))
        answered.clear()

    _exiftool_batch(paths, _RELATION_BATCH_HEAD, "Multipage markers", on_data,
                    on_no_output=unread, on_error=unread, on_done=on_done, strict=True)
    return mpg, complete


# The files the last _read_mpg_markers got no answer for (normcase paths).
# State of the script, emptied by each read (R3-S1).
_MPG_UNANSWERED = set()


def _named_unanswered(limit=10) -> str:
    """The files of _MPG_UNANSWERED, the first `limit` by name, for a log line."""
    names = sorted(Path(p).name for p in _MPG_UNANSWERED)
    if not names:
        return "(no file named: a batch failed)"
    more = f" and {len(names) - limit} more" if len(names) > limit else ""
    return ", ".join(names[:limit]) + more


def _read_mpg_pages_batch(paths: list):
    """({path str: declared page count | None}, complete) — the
    jxlphoto-pages:<N> the encoder writes on every page of a split.

    Read only for the sources the delete gate found in a group (#574), in the
    same batches as _read_mpg_markers. `complete` False when any batch could
    not be read: the gate then keeps those groups (fail closed)."""
    totals = {str(p): None for p in paths}
    index = {os.path.normcase(str(p)): str(p) for p in paths}
    complete = True
    answered = set()

    def on_data(chunk, r, data):
        for entry in data:
            src = entry.get("SourceFile")
            if src is None or entry.get("Error"):
                continue        # no answer (R2): on_done
            key = os.path.normcase(str(Path(src)))
            answered.add(key)
            rel = entry.get("Relation")
            if rel is None or key not in index:
                continue
            for token in (rel if isinstance(rel, list) else [str(rel)]):
                token = str(token).strip()
                if token.startswith(MULTIPAGE_PAGES_PREFIX):
                    try:
                        totals[index[key]] = int(token[len(MULTIPAGE_PAGES_PREFIX):])
                    except ValueError:
                        totals[index[key]] = -1     # unreadable: fail closed
                    break

    def unread(chunk, _why):
        nonlocal complete
        complete = False

    def on_done(chunk):
        nonlocal complete
        if any(os.path.normcase(str(p)) not in answered for p in chunk):
            complete = False
        answered.clear()

    _exiftool_batch(paths, _RELATION_BATCH_HEAD, "Multipage page counts", on_data,
                    on_no_output=unread, on_error=unread, on_done=on_done, strict=True)
    return totals, complete


def _reconstructed_jpeg_md5(jxl_path: Path) -> Optional[str]:
    """MD5 of the JPEG `djxl --reconstruct_jpeg` gives back from a lossless
    JPEG archive, or None when that cannot run or fails (djxl < 0.12, not an
    archive, a damaged one, an empty result)."""
    if not _tool_at_least("djxl", 0, 12):
        return None
    fd, tmp_name = _common._new_file_in(TEMP_DIR or tempfile.gettempdir(), "jxlrec_", ".jpg")
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        r = _run_captured(["djxl", "--reconstruct_jpeg", str(jxl_path), str(tmp)],
                          CJXL_TIMEOUT)
        if r.returncode != 0 or not tmp.exists() or tmp.stat().st_size == 0:
            return None
        return md5_of_file(tmp)
    except Exception:
        return None
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def _jbrd_overwrite_refusal(it) -> Optional[str]:
    """Why overwriting an existing lossless JPEG archive (jbrd) must be
    refused (#558), or None.

    A jbrd file never carries provenance markers, so the marker check let it be
    overwritten — yet this script copies such archives verbatim and
    --delete-source then deletes their source: the copy can be the only one.
    Allowed: the source's own bytes, or (both jbrd) the same JPEG back from
    djxl --reconstruct_jpeg (that photo archived again at another effort).
    Refused: a source that is no lossless archive at all, one that gives
    another JPEG back, and a file that cannot be compared (fail closed). A
    reconstruction that cannot run proves nothing: the overwrite goes ahead as
    before. Like every jbrd refusal, not relaxed by --no-overwrite-guard.
    """
    src, final = it["src"], it["final"]
    _out_jb = _jbrd_box_state(final)
    if _out_jb is None:
        # A-013's family: "cannot tell" is a refusal, never "not jbrd".
        return ("the existing output could not be read to tell whether it is a "
                "lossless JPEG archive (jbrd) — locked by another program, or gone? "
                "Run again")
    if not _out_jb:
        return None
    try:
        if md5_of_file(src) == md5_of_file(final):
            return None
    except OSError as e:
        return (f"the existing output is a lossless JPEG archive (jbrd) that could "
                f"not be compared with this source ({e})")
    src_jbrd = it.get("jbrd")
    if src_jbrd is None:
        src_jbrd = _jbrd_box_state(src)
    if src_jbrd is None:
        return ("the existing output is a lossless JPEG archive (jbrd) and this source "
                "could not be read to tell whether it is that archive — run again")
    if not src_jbrd:
        return ("the existing output is a lossless JPEG archive (jbrd) and this source "
                "is not that archive — overwriting it would destroy the only bit-exact "
                "copy of that JPEG if its source was deleted; rename one of them or "
                "write into another folder")
    theirs, ours = _reconstructed_jpeg_md5(final), _reconstructed_jpeg_md5(src)
    if theirs is None or ours is None or theirs == ours:
        return None
    return ("the existing output is the lossless archive of a DIFFERENT JPEG (djxl "
            "--reconstruct_jpeg gives other bytes) — overwriting it would destroy that "
            "JPEG if its source was deleted; rename one of them or write into another "
            "folder")


def _holds_less_why(out_info, src_info):
    """Round 129 (#1123): why a re-encode of the source JXL must not replace
    the output, a JXL of the same photo: the source is a copy that holds less
    (archived, recompressed into another folder, decoded or exported at 8
    bits, that copy archived beside it, recompressed again). Judged by the
    marks of the two (_read_source_markers_batch), nothing more is read. A
    picture of its own records an origin of its own depth (a new 8-bit export:
    tiff8, png8, jpeg); one made from a decode or an export of a JXL keeps the
    first one's (tiff16, png16) or, after --none, has none, and then an
    integrity record tells it from an old master. An output with no recorded
    depth counts as 16 bits. None = go on."""
    if out_info.get("derived"):
        return None
    origin = src_info.get("origin")
    if origin is not None and not origin.endswith("16"):
        return None
    if origin is None and "codesum" not in src_info:
        return None              # an old master, before jxlphoto-origin: as today
    less = []
    d_src = src_info.get("depth") or src_info.get("png_depth")
    d_out = out_info.get("depth") or out_info.get("png_depth") or 16
    if d_src is not None and d_src < d_out:
        less.append(f"{d_src} bits per sample, {d_out} in the existing output")
    if origin is None and out_info.get("icc") and not src_info.get("icc"):
        less.append("no colour profile")
    return ("; ".join(less)) or None


def _smaller_copy_reason(less) -> str:
    """The refusal of _holds_less_why's `less`."""
    return (f"this JXL is a smaller copy of the existing output ({less}): it was made "
            f"from a reduced decode or export of it, and replacing it would lose the "
            f"master -- move one of the two to another folder")


def _foreign_overwrite_refusals(items):
    """[(item, reason)] for every item this run is about to OVERWRITE onto an
    existing output whose provenance markers name a DIFFERENT origin.

    This used to be a warning, and only in the folder-preserving modes: "the
    source is authoritative on the overwrite path". That holds for the NEW
    source only. The existing output may be the archive of a photo whose TIFF
    an earlier encoder run deleted — then a plain sync with no deletion (every
    scheduled preset is one) overwrote that photo's only file, with no
    warning at all in the collapsing modes where same-named sources meet
    (#268's missing half). So it is a refusal now, in every mode. A markerless
    output keeps the old behaviour: nothing to compare, and refusing would
    block every archive written before the markers existed — except a lossless
    JPEG archive, which never has markers and is judged by its bytes and its
    JPEG instead (#558, _jbrd_overwrite_refusal). An UNREADABLE one is refused
    (X-A of the 2026-11-03 audit: the batch failed or stalled, so "cannot
    tell" — it may be another photo's archive); --no-overwrite-guard turns
    that refusal into a warning, like the marker one.

    A source that is a smaller copy of the output it would replace is refused
    too (_holds_less_why, #1123), whatever the flags.
    """
    targets = [it for it in items
               if not it["in_place"]
               and _action_runs(it["action"])
               and _path_state(it["final"]) != _PATH_ABSENT
               and not _would_skip(it["src"], it["final"])]
    if not targets:
        return []
    marks = _read_source_markers_batch(
        [it["final"] for it in targets] + [it["src"] for it in targets])
    refused = []
    for it in targets:
        out_info = marks.get(str(it["final"])) or {"src": None, "srcsum": None}
        src_info = marks.get(str(it["src"])) or {"src": None, "srcsum": None}
        if out_info.get("src") is None and out_info.get("srcsum") is None:
            # Markerless: nothing to compare — unless it is a lossless JPEG
            # archive, which never carries markers.
            why = _jbrd_overwrite_refusal(it)
            if why:
                refused.append((it, why))
                continue
            # (_jbrd_overwrite_refusal above refused a box that cannot be
            # read; a jbrd one it let through is judged by its bytes.)
            if out_info.get("unread") and _jbrd_box_state(it["final"]) is not True:
                # X-A: unreadable is "cannot tell", not "markerless".
                if not OVERWRITE_GUARD:
                    logger.warning(f"  OVERWRITE (overwrite guard off) | "
                                   f"{it['final'].name}: its provenance markers could "
                                   f"not be read")
                    continue
                refused.append((it, (
                    "the existing output's provenance markers could not be read (the "
                    "exiftool batch failed or stalled, or its XMP could not be parsed), so nothing proves it is not "
                    "another photo's archive — re-run once exiftool reads the folder "
                    "again")))
            continue
        less = None if DERIVATIVE else _holds_less_why(out_info, src_info)
        if less:
            refused.append((it, _smaller_copy_reason(less)))
            continue
        if not _markers_match(out_info, src_info, PROVENANCE_CHECK):
            if not OVERWRITE_GUARD:
                logger.warning(f"  OVERWRITE (overwrite guard off) | {it['final'].name}: "
                               f"its provenance markers name a different origin")
                continue
            if src_info.get("unread"):
                refused.append((it, (
                    "this source's provenance markers could not be read (the exiftool "
                    "batch failed or stalled, or its XMP could not be parsed), so nothing proves the existing output "
                    "is its archive — re-run once exiftool reads the folder again")))
                continue
            refused.append((it, (
                f"the existing output's provenance markers name a different origin "
                f"({out_info.get('src') or out_info.get('srcsum')}): another place than "
                f"this source's. It can be the JXL of another photo, perhaps the only file "
                f"left of it: then rename one of them or write into another folder. Or it "
                f"was made from this photo before its folder got a new name: then "
                + ("" if PROVENANCE_CHECK == "content" else
                   "re-run with --provenance content, and if it is still refused (the photo "
                   "was edited since) ")
                + "move the existing output to another folder and run again")))
    return refused


def _in_place_unproven(in_place, mpg_of, unanswered) -> dict:
    """{id(item): reason} of the in-place items to hold after a group-marker
    read that left `unanswered` (normcase paths) without an answer (R3-S1):
    each such file, and in its folder every item of a group whose declared
    page count (jxlphoto-pages, _read_mpg_pages_batch) is not, on every page,
    the number of its pages read here. No file named: every item (the old
    rule)."""
    if not unanswered:
        return {id(it): _MPG_UNREAD_IN_PLACE for it in in_place}
    held, folders = {}, set()
    for it in in_place:
        if os.path.normcase(str(it["src"])) in unanswered:
            held[id(it)] = _MPG_UNREAD_IN_PLACE
            folders.add(os.path.normcase(str(it["src"].parent)))
    grouped = [it for it in in_place if id(it) not in held
               and os.path.normcase(str(it["src"].parent)) in folders
               and mpg_of.get(str(it["src"]))]
    if not grouped:
        return held
    totals, _complete = _read_mpg_pages_batch([it["src"] for it in grouped])
    members = {}
    for it in grouped:
        members.setdefault((os.path.normcase(str(it["src"].parent)),
                            mpg_of[str(it["src"])]), []).append(it)
    for group in members.values():
        if all(type(totals.get(str(m["src"]))) is int
               and totals.get(str(m["src"])) == len(group) for m in group):
            continue                    # every declared page is here and read
        for m in group:
            held[id(m)] = _MPG_GROUP_UNPROVEN
    return held


def _hold_incomplete_in_place_groups(items):
    """All-or-nothing for multi-page documents REPLACED IN PLACE (mode 8, or
    mode 0 without an output folder).

    Each page of such a run is replaced by process_group, page by page; the
    per-file gates protect the bytes, but a page that is policy-skipped
    (downgrade/regeneration/jbrd) is left out of the batch while its siblings
    are still re-encoded — one document spread across two generations, exactly
    the damage the jxlphoto-mpg marker exists to prevent. The delete gate
    already keeps a group together when its sources are deleted; this extends
    the same rule to in-place replacement. Every runnable in-place page of an
    incomplete group is demoted to skip (nothing is replaced).

    Markers unreadable -> fail CLOSED (A-085, the owner's decision #2): a
    page that cannot be tied to its group could leave one document in two
    generations. Since 2.31.1-dev11 (R3-S1) what is held is what cannot be
    proven, not the whole run: each file with no answer, and in ITS folder
    every page of a group whose declared page count (jxlphoto-pages) is not
    the number of its pages read — "skip_unread", an error of the file (not
    replaced, the next run tries again). A file of that folder read without a
    group marker, and a group whose declared pages are all there and read,
    are replaced. Any doubt (no file named, a count that cannot be read):
    held. A read that names no file holds every in-place item, as before.
    """
    in_place = [it for it in items if it["in_place"]]
    if len(in_place) < 2:
        return
    mpg_of, _complete = _read_mpg_markers([it["src"] for it in in_place])
    if not _complete:
        # Only names of THIS read's files count (a reader that names none:
        # every in-place item is held, the old rule).
        unanswered = set(_MPG_UNANSWERED) & {os.path.normcase(str(it["src"]))
                                             for it in in_place}
        held = _in_place_unproven(in_place, mpg_of, unanswered)
        n_held = 0
        for it in in_place:
            if id(it) not in held:
                continue
            n_held += 1                 # held, whatever its action already was
            if not _action_runs(it["action"]):
                continue
            it["action"] = "skip_unread"
            it["reason"] = held[id(it)]
        if unanswered:
            logger.error(f"Group markers could not be read for: {_named_unanswered()} — "
                         f"{n_held} in-place file(s) were NOT replaced (those, and the "
                         f"multi-page groups in their folders that could not be proven "
                         f"complete; fail closed); the others were planned as usual. Run "
                         f"again once ExifTool can read them")
        else:
            logger.error("Group markers could not be read (a batch failed, no file "
                         "named): the in-place files of this run were NOT replaced "
                         "(fail closed) — run again once ExifTool can read them")
        in_place = [it for it in in_place if id(it) not in held]
    groups = {}
    for it in in_place:
        g = mpg_of.get(str(it["src"]))
        if g:
            # Same (folder, id) keying as the delete gate: two copies of one
            # split in different folders are different documents.
            groups.setdefault((str(it["src"].parent), g), []).append(it)
    for members in groups.values():
        if all(_action_runs(m["action"]) for m in members):
            continue
        for m in members:
            if not _action_runs(m["action"]):
                continue
            m["action"] = "skip"
            m["reason"] = ((m.get("reason") or "")
                           + " | in-place group held together: a sibling page "
                             "of the same multi-page document is not being "
                             "recompressed this run").strip(" |")
            logger.warning(
                f" GROUP HELD IN PLACE | {m['src'].name} | a sibling page of the "
                f"same multi-page document is not being recompressed — leaving "
                f"the whole group untouched")
            _note_not_perfect(m['src'], NP_SAFETY, f" GROUP HELD IN PLACE | {m['src'].name} | a sibling page of the "
                f"same multi-page document is not being recompressed — leaving "
                f"the whole group untouched", action="original kept")


def _gate_cheap_checks(it, status, final_path, processed_this_run, prov):
    """The cheap gates of pass 1 of _delete_gate for one settled item, in
    their order and with their words: (ok, reason, rt_needed). rt_needed is
    True when only the round-trip check is left (a skipped convert whose
    provenance is proven, with _verify_wanted()). ONE copy, read by pass 1
    and by the filter of the check pool (_gate_check_worth_starting).
    `prov`: the (output, source) markers read for a skipped convert."""
    src = it["src"]
    src_str = str(src)
    _replaced = (_changed_since_promoted(src_str, final_path)
                 if processed_this_run else None)
    if _source_changed_since_read(src):
        return False, ("source changed since this run read it (re-exported or rewritten "
                       "during the run?) — its current version was never archived"), False
    if _path_state(final_path) != _PATH_PRESENT:
        return False, "output missing", False
    if _replaced:
        return False, _replaced, False                       # #618
    if not (((it["action"] == "copy" or status == "copied")
             and _is_bare_codestream(final_path))
            or _verify_jxl_integrity(final_path)):
        # A verbatim copy of another program's bare codestream: the box walk
        # cannot read one (and would log a refusal), and the MD5 against its
        # source below is the proof (rc8, S2).
        return False, "output failed integrity check", False
    if not _flush_to_disk(final_path):
        return False, "output could not be flushed to disk", False   # #617
    # Round 115 (U-04): an output whose codestream is not the one its
    # integrity record names (or cannot be checked) proves nothing; nor is a
    # source judged by a decode of it when its own record fails. Without a
    # record (written before 2.31.1): as before.
    _cs_why = _codesum_refusal(final_path)
    if _cs_why:
        return False, f"the output: {_cs_why}", False
    if status == "skipped":
        _cs_why = _codesum_refusal(src)
        if _cs_why:
            return False, f"the source: {_cs_why}", False
    # Round 123 (the checker's M-1): the output holds the source's tag box as
    # it was, with the mark that names it (a box that cannot be read, a mark
    # without its box or a box without its mark keeps the source).
    _tb_why = _tagbox_carry_problem(src, final_path) or _tagbox_mark_problem(final_path)
    if _tb_why:
        return False, f"the tag box: {_tb_why}", False
    if _origin_unread_of(src):
        # rc8 (Fable's W3): the re-encode got no jxlphoto-origin, and only
        # this file can give it one; a page kept so keeps its group.
        return False, ("its marks could not be read: its re-encode carries no "
                       "jxlphoto-origin, which only this file can give it"), False
    # Round 124 (D-5): a re-encode that left out what jxl->jxl cannot carry
    # (the reported verdict of convert_one) keeps its source.
    _meta_why = _metadata_keep_reason(src)
    if _meta_why:
        return False, f"its output leaves metadata out: {_meta_why}", False
    if it["action"] == "copy" or status == "copied":
        # A verbatim copy is provable byte-for-byte — the strongest gate there
        # is, so it is required, not optional. Status "copied" covers the
        # KEEP_SMALLER fallback too: action stays "convert", but the output is
        # a byte-copy of the source and must pass the same check. The MD5 is
        # also required when the output PREDATES this run (status "skipped",
        # admitted by --delete-skipped with an action of "copy"). Fail closed:
        # no proof, no delete.
        try:
            if md5_of_file(src) != md5_of_file(final_path):
                return False, "copy MD5 mismatch", False
        except OSError as e:
            return False, f"copy MD5 could not be checked: {e}", False
        return True, "", False
    if status == "skipped":
        # The source is deleted on the strength of a PRE-EXISTING output this
        # run never wrote. For a skipped CONVERT that proof is the provenance
        # marker pair the recompressor copies verbatim from the source: without
        # it a valid, newer same-named output from an unrelated photo would
        # certify the deletion. A skipped COPY never reaches here.
        out_info, src_info = prov
        if out_info is None:
            return False, "existing output's provenance marker could not be read", False
        if not _markers_match(out_info, src_info, PROVENANCE_CHECK):
            return False, "existing output carries no matching provenance marker", False
        if not _markers_prove_archive(out_info, src_info, PROVENANCE_CHECK):
            return False, ("existing output was made from an EARLIER version of this "
                           "master (its jxlphoto-srcsum differs) — re-run with "
                           "--overwrite"), False
        # Round 124 (D-5): what the existing output carries of its source's
        # metadata, checked as it is (never the run's error: this run did
        # not write it). A derivative never reaches a delete.
        _verdict = _metadata_judge(src, final_path, "jxl->jxl", name=final_path.name)
        if _verdict:
            return False, f"existing output: metadata {_verdict[0]}: {_verdict[1]}", False
        return True, "", _verify_wanted()
    return True, "", False


def _gate_check_worth_starting(cheap) -> bool:
    """Would pass 1 reach the round-trip check of this item? Only when every
    cheap gate before it passed (_gate_cheap_checks' answer): a check is
    never started for a source those gates already keep."""
    ok, _reason, rt_needed = cheap
    return bool(ok and rt_needed)


def _gate_check_workers(workers, n, max_pixels) -> int:
    """How many round-trip checks the gate runs at once: the run's worker
    count, already capped by memory (_memory_capped_pipeline budgets each
    worker at least a side step, _SIDE_STEP_BYTES_PER_PIXEL, which holds the
    two decoded images a check compares), and no more checks than fit in the
    memory budget at that side-step size, nor more than there are checks."""
    cap = max(1, int(workers or 1))
    if WORKER_MEMORY_FRACTION > 0:
        avail, _budget = _available_memory_bytes()
        if avail is not None:
            pixels = max_pixels if max_pixels > 0 else _UNKNOWN_IMAGE_PIXELS
            fit = int(avail * WORKER_MEMORY_FRACTION // (pixels * _SIDE_STEP_BYTES_PER_PIXEL))
            cap = min(cap, max(1, fit))
    return max(1, min(cap, int(n)))


def _gate_roundtrip_task(src, final_path, src_d):
    """One round-trip check of the gate's pool. A Ctrl+C pressed before it
    starts means it never decodes (#702: nothing is deleted after a press)."""
    if _interrupted():
        return False, "interrupted with Ctrl+C"
    return _verify_roundtrip_jxl(src, final_path, src_d, CJXL_DISTANCE)


def _delete_gate(items, results, promoted, workers=1):
    """Delete sources after everything else succeeded. Fail-CLOSED on every
    check: an unverifiable output blocks the deletion, never waves it through.

    `workers` (the run's memory-capped worker count) sizes the pool of the
    round-trip checks of outputs that already existed (R3-S2): read in order
    where pass 1 called them, as the encoder's _delete_sources does.

    In-place items are excluded — their source was already replaced (or kept)
    inside process_group; there is nothing left to delete.

    Multi-page documents are deleted as a GROUP: every page sharing a
    jxlphoto-mpg id must pass its own gates, otherwise NO page of the group
    is deleted. Deleting page 0 while a failed page survived would spread one
    document across two folders and leave the remaining page pointing at a
    master that no longer exists.

    Returns the gate's own failures, [(what, why)]: a refusal of the WHOLE
    run (the group markers could not be read) is an error of the run — exit
    1, in the JSON summary (the owner's decision #3). A per-file KEEP is not.
    """
    gate_errors = []
    if not DELETE_SOURCE:
        # --delete-skipped only WIDENS what --delete-source covers: without
        # it the pair is inert (main() forces DELETE_SKIPPED off and warns;
        # this belt-and-braces keeps the gate itself from ever deleting on
        # the widened flag alone).
        return gate_errors

    deletables = [it for it in items if not it["in_place"]]
    mpg_of, mpg_complete = _read_mpg_markers([it["src"] for it in deletables])
    if not mpg_complete:
        # Fail closed: an unreadable marker cannot prove a page is standalone,
        # so no source in this run may be deleted. Without this, a page whose
        # marker read failed was treated as a lone group and deleted while the
        # siblings that complete its document could be kept (or vice versa).
        _delete_stats["kept"] += len(deletables)
        for _it in deletables:
            _note_kept(_it["src"], NP_ENVIRONMENT, "the group markers of the run could not "
                       "be read: nothing was deleted")
        logger.error(f"Group markers could not be read for: {_named_unanswered()} — "
                     f"NOTHING will be deleted (fail closed). Fix the exiftool "
                     f"failure and re-run; the outputs are already written.")
        gate_errors.append(("(delete gate)", "group markers could not be read for the "
                            "whole run — nothing was deleted"))
        return gate_errors

    # Cross-run provenance for the --delete-skipped path: a SKIPPED source is
    # deleted on the strength of a PRE-EXISTING output this run never wrote.
    # Verifying that output's structure alone would delete a source whose
    # same-named "archive" is an unrelated photo's output (real data loss — the
    # modes that collapse folder structure already refuse this at the plan
    # stage, but modes 1/3 write beside the source and had no proof at all).
    # The recompressor copies the source's jxlphoto-src/srcsum markers verbatim
    # into its output, so marker equality is the proof. Only action "convert"
    # needs it: a copy is proven byte-for-byte by the MD5 gate below. One
    # batched exiftool pass for the whole run; an unreadable marker fails
    # CLOSED (the source is kept).
    _prov_needed = [it for it in deletables
                    if DELETE_SKIPPED
                    and results.get(str(it["src"]), ("error",))[0] == "skipped"
                    and it["action"] == "convert"
                    and _path_state(Path(results.get(str(it["src"]),
                                          ("error", str(it["final"])))[1])) == _PATH_PRESENT]
    _prov_info = {}
    if _prov_needed:
        _prov_paths = []
        for it in _prov_needed:
            _prov_paths.append(it["final"])
            _prov_paths.append(it["src"])
        _prov_marks = _read_source_markers_batch(_prov_paths)
        for it in _prov_needed:
            _prov_info[id(it)] = (
                _prov_marks.get(str(it["final"])) or {"src": None, "srcsum": None},
                _prov_marks.get(str(it["src"])) or {"src": None, "srcsum": None},
            )

    # Pass 1: decide per file, WITHOUT deleting yet. EVERY page is recorded,
    # including the ones that will never be deleted this run (conversion
    # failed, policy skip, refused, aborted): those are exactly the siblings
    # the group veto below has to see. Leaving them out made a group whose
    # IR page FAILED look like a one-page group, and page 0 was deleted alone.
    #
    # R3-S2: the cheap gates of every settled item run first, ONCE
    # (_gate_cheap_checks), and the round-trip checks of the items they pass
    # start up front in a pool of the run's memory-capped worker count
    # (_gate_check_workers) — the encoder's design (_delete_sources). The loop
    # below reads each result where it used to call the check: same order,
    # same reasons. A source's own check ends before its own delete (pass 3).
    def _place(it):
        src_str = str(it["src"])
        status, final_str = results.get(src_str, ("error", str(it["final"])))
        processed_this_run = src_str in promoted
        settled = processed_this_run or (DELETE_SKIPPED and status == "skipped")
        return status, Path(final_str), processed_this_run, settled

    cheap = {}
    for it in deletables:
        status, final_path, processed_this_run, settled = _place(it)
        if not settled or _interrupted():
            continue
        cheap[id(it)] = _gate_cheap_checks(it, status, final_path, processed_this_run,
                                           _prov_info.get(id(it), (None, None)))
    checks, check_pool = {}, None
    todo = [it for it in deletables
            if id(it) in cheap and _gate_check_worth_starting(cheap[id(it)])]
    if todo:
        check_pool = ThreadPoolExecutor(max_workers=_gate_check_workers(
            workers, len(todo), max(int(it.get("pixels") or 0) for it in todo)))
        for it in todo:
            checks[id(it)] = check_pool.submit(
                _gate_roundtrip_task, it["src"], _place(it)[1], it["src_d"])
    decisions = []  # (it, status, final_path, ok, reason, settled)
    try:
        for it in deletables:
            status, final_path, processed_this_run, settled = _place(it)
            if not settled:
                # Never deleted, never counted as a KEEP (its own failure or skip
                # is already reported) — but it still vetoes its group.
                decisions.append((it, status, final_path, False,
                                  "not converted in this run", False))
                continue
            if _interrupted():
                # A Ctrl+C keeps every source (#702), so none of the checks
                # — a round-trip decode each — is worth waiting for (the review
                # of rc8's fixes: one press must stop the gate before them).
                decisions.append((it, status, final_path, False,
                                  "interrupted with Ctrl+C", True))
                continue
            ok, reason, rt_needed = cheap.get(id(it)) or _gate_cheap_checks(
                it, status, final_path, processed_this_run,
                _prov_info.get(id(it), (None, None)))
            if ok and rt_needed:
                try:
                    _fut = checks.get(id(it))
                    if _fut is not None:
                        _rt_ok, detail = _future_result(_fut)
                    else:
                        _rt_ok, detail = _gate_roundtrip_task(it["src"], final_path,
                                                              it["src_d"])
                except Exception as e:
                    # A check that raised (a MemoryError in its comparison)
                    # keeps THIS source, and the gate goes on judging the
                    # others (the encoder's rule, Fable's review S3).
                    _rt_ok, detail = False, (f"the check itself failed "
                                             f"({type(e).__name__}: {e})")
                if not _rt_ok:
                    # R4-S4: a check a Ctrl+C cancelled says what the other
                    # interrupted sources say.
                    ok, reason = False, (detail if detail == "interrupted with Ctrl+C"
                                         else f"round-trip verification failed: {detail}")
            decisions.append((it, status, final_path, ok, reason, True))
    finally:
        if check_pool is not None:
            check_pool.shutdown(wait=True, cancel_futures=True)

    # Pass 2: a group is only as deletable as its weakest page. The veto is
    # keyed by source path: `decisions` and the group lists hold references
    # to the same tuples, so the pass-3 loop must see the veto through a
    # separate set — reassigning the tuple inside a member list would leave
    # `decisions` untouched.
    vetoed = set()
    by_group = {}
    for dec in decisions:
        _g = mpg_of.get(str(dec[0]["src"]))
        if _g:
            # Keyed by FOLDER too, like the decoder's grouping: the id hashes
            # the source TIFF, so two copies of one split in two folders share
            # it without being the same document.
            by_group.setdefault((str(dec[0]["src"].parent), _g), []).append(dec)
    # A group is only whole when every page the split produced is in this run
    # (#574): a single-file input, or a sibling filtered out by the mode or a
    # rename, made one page look like a lone group, and it was deleted while
    # its siblings stayed — the document split across two folders. Read only
    # for grouped sources that would otherwise be deleted.
    _short = {}             # group key -> (pages here, pages declared)
    _grouped = [m[0]["src"] for members in by_group.values()
                if all(x[3] for x in members) for m in members]
    if _grouped:
        _totals, _totals_complete = _read_mpg_pages_batch(_grouped)
        for _g, members in by_group.items():
            if not all(m[3] for m in members):
                continue
            declared = [_totals.get(str(m[0]["src"])) for m in members]
            if not _totals_complete or any(d == -1 for d in declared):
                _short[_g] = (len(members), None)
            elif any(d is not None and d > len(members) for d in declared):
                _short[_g] = (len(members), max(d for d in declared if d is not None))
    for _g, members in by_group.items():
        if all(m[3] for m in members) and _g not in _short:
            continue        # whole group passed (or a lone page): decide alone
        for m in members:
            if m[3]:
                vetoed.add(str(m[0]["src"]))
    _short_reason = {str(m[0]["src"]): _short[_g]
                     for _g, members in by_group.items() if _g in _short
                     for m in members}

    # Pass 3: apply. A multi-page group's deletes run with Ctrl+C held
    # (_run_with_ctrl_c_held): a press during them waits until the group is
    # done (rc8, Fable's W1: one press cut a group, and every later run kept
    # the rest "for good"), then a first one stops the run and a second one
    # raises. A press before the group keeps it whole (_interrupted).
    group_of = {str(m[0]["src"]): _g for _g, members in by_group.items()
                if len(members) > 1 for m in members}

    def _changed_now(it, final_path):
        """A-014: pass 1 judged the source and its output, pass 3 deletes —
        after every other file's checks (a round-trip decode each, with
        --delete-skipped). Asked again right before the unlink: the source
        still the file this run read, the output still the one it wrote."""
        src_str = str(it["src"])
        if _source_changed_since_read(it["src"]):
            return ("source changed since this run read it (re-exported or "
                    "rewritten during the run?) — its current version was never "
                    "archived")
        if src_str in promoted:
            return _changed_since_promoted(src_str, final_path)
        return None

    # Pages of a group whose identity check fails right before the deletes:
    # src str -> reason; their siblings are kept with them (all or nothing).
    recheck = {}

    def _apply(it, status, final_path, ok, reason, settled):
        if not settled:
            return
        if ok and _interrupted():
            # #702 (review S2): no source is deleted after a Ctrl+C (the
            # recompressor used to run its gate after one, as in rc4).
            ok, reason = False, "interrupted with Ctrl+C"
        if ok and str(it["src"]) in recheck:
            ok, reason = False, recheck[str(it["src"])]
        elif ok and str(it["src"]) not in group_of:
            _why_now = _changed_now(it, final_path)
            if _why_now:
                ok, reason = False, _why_now
        if ok and str(it["src"]) in _short_reason:
            _k, _n = _short_reason[str(it["src"])]
            ok, reason = False, (
                f"only {_k} of the {_n} pages of its multi-page document are in "
                f"this run — the group is kept together" if _n else
                "the page count of its multi-page document could not be read — "
                "the group is kept together")
        elif ok and str(it["src"]) in vetoed:
            ok, reason = False, ("sibling page of the same multi-page document "
                                 "did not pass its gates — the group is kept "
                                 "together")
        src = it["src"]
        if not ok:
            _delete_stats["kept"] += 1
            logger.warning(f" KEEP ({reason}) | {src.name}")
            _note_kept_line(src, f" KEEP ({reason}) | {src.name}")
            return
        try:
            with _common._source_held(_G, src):
                src.unlink()
            if status == "skipped":
                _delete_stats["deleted_archived"] += 1
            else:
                _delete_stats["deleted"] += 1
            logger.info(f" DELETED | {src.name}")
        except OSError as e:
            logger.error(f" DELETE FAILED | {src.name} | {e}")
            _delete_stats["kept"] += 1
            _note_kept(src, NP_ENVIRONMENT, f"could not delete source: {e}")

    done = set()
    for _d in decisions:
        _s = str(_d[0]["src"])
        if _s in done:
            continue
        _grp = group_of.get(_s)
        if _grp is None:
            done.add(_s)
            _apply(*_d)
            continue
        _members = [x for x in decisions if group_of.get(str(x[0]["src"])) == _grp]
        done.update(str(x[0]["src"]) for x in _members)
        # A-014: EVERY page is checked again before the group's first unlink.
        _failed_now = {}
        for x in _members:
            if x[5] and x[3]:
                _w = _changed_now(x[0], x[2])
                if _w:
                    _failed_now[str(x[0]["src"])] = _w
        if _failed_now:
            for x in _members:
                _s2 = str(x[0]["src"])
                recheck[_s2] = _failed_now.get(_s2, (
                    "a sibling page of the same multi-page document changed since this "
                    "run read it — the group is kept together"))
        _run_with_ctrl_c_held(
            lambda _m=_members: [_apply(*x) for x in _m],
            on_deferred=lambda: logger.warning(
                "  Ctrl+C waited until this group's deletes were done"))
    return gate_errors

def _preflight_space(items):
    """Advisory free-space check: the destination volume should hold the worst
    case (every output as big as its source — possible with KEEP_SMALLER's
    verbatim copies), and staging two of the largest files in flight."""
    by_volume = {}
    for it in items:
        if it["in_place"]:
            continue    # a replacement needs no net new space at the destination
        try:
            need = it["src"].stat().st_size
        except OSError:
            continue
        anchor = it["final"].parent
        while not anchor.exists() and anchor != anchor.parent:
            anchor = anchor.parent
        key = os.path.normcase(str(anchor))
        by_volume.setdefault(key, [anchor, 0])
        by_volume[key][1] += need
    for _key, (anchor, need) in by_volume.items():
        try:
            free = shutil.disk_usage(anchor).free
        except OSError:
            continue
        if free < need:
            logger.warning(f"Space preflight: {anchor} holds {_fmt_size(free)} free but the "
                           f"batch may need up to {_fmt_size(need)} there (worst case). "
                           f"The disk-full abort will stop the run if it actually fills.")
    if TEMP2_DIR is not None and items:
        # Same guard the first loop above has: a source can vanish between the
        # plan and this estimate (another process, a concurrent --delete-source
        # run). A raw OSError here escaped main() with a traceback, no summary
        # and no documented exit code.
        sizes = []
        for it in items:
            try:
                sizes.append(it["src"].stat().st_size)
            except OSError:
                continue  # vanished between the plan and the preflight
        largest = sorted(sizes, reverse=True)[:2]
        peak = sum(largest)
        try:
            free = shutil.disk_usage(TEMP2_DIR).free
        except OSError:
            free = None
        if free is not None and free < peak:
            logger.warning(f"Space preflight: staging {TEMP2_DIR} holds {_fmt_size(free)} "
                           f"free; up to {_fmt_size(peak)} may be in flight at once.")


def _ask_batch_resolution(asks):
    """Interactive one-shot answer for every file whose policy is "ask".

    Grouped by category so one answer covers the whole batch — prompting per
    file inside the worker pool is not an option (threads cannot prompt).
    Non-interactive stdin (wrapper, manifest, scheduled task) fails CLOSED:
    every "ask" becomes a skip.
    """
    if not asks:
        return
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        logger.warning(f"{len(asks)} file(s) need a decision (policy 'ask') but this "
                       f"run is non-interactive — skipping them. Pass "
                       f"--on-downgrade/--on-regeneration/--on-unknown/--on-scan to decide "
                       f"unattended.")
        for it in asks:
            it["action"] = "skip"
        return
    by_cat = {}
    for it in asks:
        by_cat.setdefault(it["category"], []).append(it)
    for cat, group in by_cat.items():
        print()
        print(f"  {len(group)} file(s) classified as '{cat}':")
        for it in group[:5]:
            print(f"    {it['src'].name} — {it['reason']}")
        if len(group) > 5:
            print(f"    ... and {len(group) - 5} more")
        print("  [c]onvert anyway / c[o]py original / [s]kip  (default: skip)")
        try:
            answer = input("     > ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            answer = ""
        action = {"c": "convert", "o": "copy", "co": "copy", "copy": "copy",
                  "convert": "convert"}.get(answer, "skip")
        logger.info(f"Interactive decision for '{cat}' files: {action} ({len(group)})")
        for it in group:
            it["action"] = action


# ---------------------------------------------------------------------------
# --refresh-explorer-thumbnails: JXLs that already exist, their thumbnail and
# the place of their EXIF
# ---------------------------------------------------------------------------
def _codestream_sha256(jxl_path):
    """SHA-256 of the whole codestream (the bytes _codestream_fingerprint
    samples), or None. The refresh compares it before and after its edit."""
    h = hashlib.sha256()
    try:
        with open(jxl_path, "rb") as f:
            end = f.seek(0, 2)
            f.seek(0)
            if f.read(2) == b"\xff\x0a":
                spans = [(0, end)]
            else:
                spans, pos = [], 0
                while pos + 8 <= end:
                    f.seek(pos)
                    size, typ = struct.unpack(">I4s", f.read(8))
                    hdr = 8
                    if size == 1:
                        size = struct.unpack(">Q", f.read(8))[0]
                        hdr = 16
                    elif size == 0:
                        size = end - pos
                    if size < hdr:
                        return None
                    skip = {b"jxlc": 0, b"jxlp": 4}.get(typ)
                    if skip is not None and size - hdr >= skip:
                        spans.append((pos + hdr + skip, size - hdr - skip))
                    pos += size
            if not spans:
                return None
            for off, n in spans:
                f.seek(off)
                while n > 0:
                    chunk = f.read(min(n, 1 << 20))
                    if not chunk:
                        return None
                    h.update(chunk)
                    n -= len(chunk)
    except (OSError, struct.error):
        return None
    return h.hexdigest()


def _wrap_bare_codestream(path: Path) -> None:
    """Rewrite a bare codestream file (FF 0A) as a container holding it in a
    jxlc box: exiftool cannot add metadata to a bare one. The codestream
    bytes are unchanged."""
    with open(path, "rb") as f:
        if f.read(2) != b"\xff\x0a":
            return
        f.seek(0)
        cs = f.read()
    head = (b"\x00\x00\x00\x0cJXL \r\n\x87\n"
            + struct.pack(">I4s4sI4s", 20, b"ftyp", b"jxl ", 0, b"jxl "))
    if 8 + len(cs) < 2 ** 32:
        jxlc = struct.pack(">I4s", 8 + len(cs), b"jxlc")
    else:
        jxlc = struct.pack(">I4sQ", 1, b"jxlc", 16 + len(cs))
    with open(path, "wb") as f:
        f.write(head + jxlc)
        f.write(cs)


# In the detail of a file whose EXIF was moved; the run's summary counts it.
_CAMERA_PUT = "camera data put where IrfanView reads it"
_SIGNED = "it may hold a signature (C2PA), which any change would break"


def _too_small_for_a_picture(jxl_path):
    """Would _add_explorer_thumbnail say "small"? None when that cannot be told. A small
    file only is decoded for it, and nothing is written into it."""
    sides, size = _common._header_sides(jxl_path), int(EXPLORER_THUMBNAIL_SIZE)
    if sides and max(sides) < size:
        return True
    limit = float(EXPLORER_THUMBNAIL_MAX_SHARE) * Path(jxl_path).stat().st_size
    if limit > 1.5 * size * size:           # no JPEG of that size takes as much
        return False
    with tempfile.TemporaryDirectory(prefix="jxlrec_thumb_", dir=TEMP_DIR) as ttmp:
        jpeg = _make_explorer_thumbnail(jxl_path, ttmp)
    return None if jpeg is None else len(jpeg) > limit


def _refresh_one_thumbnail(jxl_path: Path, dry_run: bool, policy=None, may_camera=True,
                           expect=None, note=None, sure=False):
    """(status, detail) for one existing JXL. status: written / removed /
    reordered / current / skipped / error. "reordered": only boxes were
    moved — the EXIF to the front, plain and at offset 0, where IrfanView reads
    it (_exif_place: files of other programs, #561's of v2.17.0-v2.19.0) and/or
    the existing thumbnail box back before the codestream (E-G: a restamp or
    adopt stamp had moved it to the end; jxl-thumb still read it there, a
    reader that stops at the image data would not); written/removed do the
    EXIF too when needed and say so in the detail. EXPLORER_THUMBNAIL "keep"
    does the EXIF alone. An EXIF IrfanView shows stays where it is, unless the
    new thumbnail would push it out of its reach.

    Left alone, and said: a file with a signature box (only a thumbnail is
    taken out of it), an EXIF that is damaged, doubled or that two readers read
    differently.

    The file is edited only through a temp copy beside it. Of the copy is
    proven: the codestream (SHA-256), every other box byte for byte, the EXIF
    block byte for byte, that IrfanView finds it, the box chain. Then its own
    modified date goes back on, it is flushed, the file is looked at once more
    (_changed_since, against its date from before the first look), and an
    atomic same-folder os.replace. Keeping the date matters: the encoder's sync
    compares it with the TIFF's, and a TIFF re-exported since must still read as
    newer.

    For a list (_order_one): `policy` in place of EXPLORER_THUMBNAIL; `may_camera`
    False: the EXIF is never moved; `expect`: the (size, date) the file must have
    still; `note`, a dict, gets "did" (camera, picture), "state" (left, unknown)
    and "reason", by the codes above ORDER_LIST_KIND in jxl_photo_common.py. `sure`: a dry
    run that finds out whether the file is too small for a picture, as the real run will."""
    policy = EXPLORER_THUMBNAIL if policy is None else policy
    note = {} if note is None else note
    note.update(did=[], state="left", reason="")

    def error(reason, words, state="left"):
        note.update(did=[], state=state, reason=reason)
        return "error", words
    try:
        st = jxl_path.stat()
    except OSError as e:
        return error("open", f"the file could not be read ({e.strerror or e})")
    if expect is not None and (st.st_size, st.st_mtime_ns) != tuple(expect):
        return error("changed", "its size or date is not the one of the look")
    if _common._waits_in_cloud(st):
        note["reason"] = "cloud"
        return "skipped", "it waits in the cloud, not on this disk: left as it is"
    _jb = _jbrd_box_state(jxl_path)
    if _jb is None:
        # A-013: "cannot tell" is never "not a jbrd container" — not edited.
        return error("open", "the file could not be read")
    if _jb:
        note["reason"] = "packed"
        _hidden = _exif_place(jxl_path)[0] in ("compressed", "behind", "offset")
        return "skipped", ("JPEG recovery (jbrd) container: never edited here"
                           + ("; menu 7 (--repair-jbrd) puts its camera data where "
                              "IrfanView reads it" if _hidden else ""))
    # A cut or empty file is damaged; ExifTool, asked first, only says that it cannot read it.
    whole = _common._jxl_whole(jxl_path)
    if whole is None:
        return error("open", "the file could not be read")
    fp = _codestream_fingerprint(jxl_path) if whole else None
    if fp is None:
        return error("damaged", "not a JPEG XL file, or not a whole one")
    # Round 115 (checker M-2): the thumbnail is made from a decode; a master
    # whose codestream is not the one its integrity record names (or cannot
    # be checked) is neither decoded nor rewritten.
    _cs_why = _codesum_refusal(jxl_path)
    if _cs_why:
        return error(*(("tool", f"{_cs_why} -- left as it is", "unknown")
                       if _cs_why.startswith(_common.CODESUM_UNREAD)
                       else ("damaged", f"{_cs_why} -- left as it is")))
    current = _thumbnail_box_fingerprint(jxl_path)
    misplaced = _thumbnail_box_misplaced(jxl_path)
    if current is None or misplaced is None:
        return error("damaged", "not a JPEG XL file, or not a whole one")
    place, place_why = _exif_place(jxl_path)
    if place == "unread" and place_why != _common._EXIF_PLACE_WORDS["unread"]:
        return error("open", place_why)
    signed = _common._holds_signature_box(jxl_path)
    ahead = _common._exif_before_image(jxl_path)

    # The EXIF: `blob` when it goes to the front, `left` why it does not.
    blob, left, left_code = None, "", ""
    if not may_camera:
        pass
    elif place in ("compressed", "behind", "offset"):
        if signed:
            left, left_code = f"{place_why}, left as it is", "signed"
        else:
            try:
                blob = _common._exif_block_for_front(_G, jxl_path)
            except (_common._RawTiffError, OSError, RuntimeError,
                    subprocess.SubprocessError) as e:
                left = f"its camera data is left as it is: {e}"
                left_code = ("exif" if isinstance(e, _common._RawTiffError)
                             and not isinstance(e, _common._ToolSilent)
                             and not isinstance(e.__cause__, (ImportError, MemoryError))
                             else "tool")
    elif place == "unread" or (place == "several" and not _shown_in_irfanview(jxl_path)):
        left = f"its camera data is left as it is: {place_why}"
        left_code = "several" if place == "several" else "exif"
    camera = blob is not None

    action, why_not = None, ""      # action: "write" / "remove" / None
    code = ""                       # of why_not
    if policy == "keep":
        if place == "none":
            why_not, code = "no camera data in it", "no_exif"
    elif policy == "off":
        if current:
            action = "remove"
        else:
            why_not = "no thumbnail"
    else:
        if policy == "auto" and not _jxl_thumb_installed():
            _kind, lossy = _jxlinfo_colour(jxl_path)
            if lossy is None:
                why_not, code = "jxlinfo could not tell lossy from lossless", "tool"
            elif lossy:
                code = "lossy"
                why_not = ("lossy (EXPLORER_THUMBNAIL = auto without jxl-thumb "
                           "installed: lossless only)")
        if not why_not and current != fp:
            if signed:
                why_not, code = "no thumbnail put in", "signed"
            elif place == "several" and not ahead:
                code = "several"
                why_not = ("more than one EXIF block behind the first of the image: a "
                           "thumbnail before them could hide it from IrfanView")
            else:
                action = "write"
    # A box rewrite (write/remove) places the thumbnail itself; only a file
    # left otherwise alone needs its misplaced box moved.
    relocate = (bool(misplaced) and action is None and policy != "keep"
                and not signed and (place != "several" or ahead))
    # An EXIF that shows from behind the first piece of the image (cjxl's plain
    # boxes): a thumbnail in front of that piece would push it out of reach.
    follow = place == "shown" and not ahead and (action == "write" or relocate)
    if follow and not may_camera:
        action, relocate, follow = None, False, False
        why_not, code = ("a small picture would hide its camera data from IrfanView, and "
                         "moving those was not allowed"), "hides"
    # (What stays undone: the camera data first, they are the graver of the two.)
    note["reason"] = left_code or code
    note["state"] = "unknown" if note["reason"] == "tool" else "left"
    if action is None and not camera and not relocate:
        said = "; ".join(w for w in (why_not, left) if w)
        if signed and (left or why_not == "no thumbnail put in"):
            said += f": {_SIGNED}"
        if policy == "keep" and not said:
            return "current", "IrfanView shows its camera data"
        return ("skipped" if why_not or (left and policy == "keep")
                else "current"), said
    if not os.access(jxl_path, os.W_OK):
        return error("read_only", "the file is read-only: left as it is")
    note["did"] = (["camera"] if camera or follow else []) + (
        ["picture"] if action or relocate else [])
    said = "; ".join(m for m, on in (
        (f"{_CAMERA_PUT} (it was: {place_why})", camera),
        ("thumbnail box moved before the codestream", relocate), (left, left)) if on)
    status = {"write": "written", "remove": "removed", None: "reordered"}[action]
    if dry_run and action == "write" and sure:
        small = _too_small_for_a_picture(jxl_path)
        if small is None:
            return error("tool", "the thumbnail could not be made (see the warning)", "unknown")
        if small:
            note.update(did=["camera"] if camera else [], reason=note["reason"] or "small")
            if not camera:
                return "skipped", "; ".join(
                    w for w in ("small file: decodes fast without one", left) if w)
            status = "reordered"
    if dry_run:
        return status, "dry run" + (f"; {said}" if said else "")
    before = _codestream_sha256(jxl_path)
    if before is None:
        return error("open", "could not read the codestream")
    tmp = jxl_path.parent / f"{uuid.uuid4().hex}_{jxl_path.name}.tmp"
    with tempfile.TemporaryDirectory(prefix="jxlrec_thumb_", dir=TEMP_DIR) as ttmp:
        try:
            with open(jxl_path, "rb") as f:
                bare = f.read(2) == b"\xff\x0a"
            others = None if bare else _common._boxes_beside_exif(jxl_path)
            exif = _common._exif_boxes_of(jxl_path)
            shutil.copy2(str(jxl_path), str(tmp))
            _wrap_bare_codestream(tmp)
            if camera:
                _common._put_exif_first(tmp, blob)
            if relocate:
                _move_thumbnail_before_codestream(tmp)
            if action == "write":
                added = _add_explorer_thumbnail(tmp, ttmp)
                if added == "small":
                    note.update(did=["camera"] if camera else [],
                                reason=note["reason"] or "small")
                if added == "small" and not camera:
                    return "skipped", "; ".join(
                        w for w in ("small file: decodes fast without one", left) if w)
                if added == "small":
                    status, follow = "reordered", False
                elif added != "written":
                    return error("tool", "the thumbnail could not be made (see the warning)",
                                 "unknown")
            elif action == "remove":
                _write_thumbnail_box(tmp, None, None)
            if follow:
                blob = _common._exif_block_for_front(_G, jxl_path)
                _common._put_exif_first(tmp, blob)
            if _codestream_sha256(tmp) != before:
                return error("proof", "the codestream changed — file left untouched")
            if others is not None and _common._boxes_beside_exif(tmp) != others:
                return error("proof", "another box changed — file left untouched")
            if blob is None:
                if _common._exif_boxes_of(tmp) != exif:
                    return error("proof", "the EXIF changed — file left untouched")
            elif _common._exif_blob_of(_G, tmp, "jxl") != blob:
                return error("proof", "the EXIF changed — file left untouched")
            if (camera or place == "shown") and _exif_place(tmp)[0] != "shown":
                return error("proof", "IrfanView would not show the camera data of the edited "
                                      "copy — file left untouched")
            if not _verify_jxl_integrity(tmp):
                return error("proof", "the edited copy failed the integrity check — file left "
                                      "untouched")
            os.utime(str(tmp), ns=(st.st_atime_ns, st.st_mtime_ns))
            facts = _common._windows_facts(jxl_path)
            if not _flush_to_disk(tmp):         # #1115
                return error("full", "the edited copy could not be flushed to the disk — file "
                                     "left untouched")
            if _changed_since(jxl_path, st):    # right before the swap, after the flush
                return error("changed", "the file changed while it was being worked on "
                                        "(another program or run?) — left untouched")
            with _common._source_held(_G, jxl_path):
                os.replace(str(tmp), str(jxl_path))
            # Only now: with an old day of birth another run's sweep takes the copy.
            _common._set_windows_facts(jxl_path, facts)
        except Exception as e:
            known = _common._refusal_of(e)
            return error(*known) if known else error("tool", str(e), "unknown")
        finally:
            _common._unlink_own_temp(tmp)
    return status, said


def _order_one(row, did, dry_run=False):
    """The JXL `row` of --only LIST, or of a look: (state, reason, words), `did` gets
    the mends (_common._order_run; the table: above ORDER_LIST_KIND)."""
    f = row.path
    box = _jbrd_box_state(f)
    if box is None:
        return "left", "open", "it cannot be read (open in another program?)"
    if box:
        return "elsewhere", "packed", ""
    if _stat_identity(f) != (row.size, row.date):
        return "left", "changed", "its size or date is not the one of the look"
    if not row.may & {"camera", "picture"}:
        return "left", "not_packed", "there is no JPEG in it"
    note = {}
    status, words = _refresh_one_thumbnail(
        f, dry_run, policy=EXPLORER_THUMBNAIL if "picture" in row.may else "keep",
        may_camera="camera" in row.may, expect=(row.size, row.date), note=note, sure=True)
    if status not in ("error", "skipped"):
        did += note["did"]
    if not did and status == "current" and not note["reason"]:
        return "right", "", ""
    return note["state"], note["reason"], words


def _order(args) -> int:
    """--refresh-explorer-thumbnails for a program: --only LIST, or a dry run with
    --answer. The exit code."""
    if args.only is not None:
        return _common._order_run(_G, args, args.only, _order_one, min(args.workers, 4))
    files, unread, leftovers = _common._every_jxl(args.input)
    may = frozenset({"camera"} if EXPLORER_THUMBNAIL == "keep" else {"camera", "picture"})
    rows = [_common._OrderRow(f, *(_stat_identity(f) or (None, None)), may) for f in files]
    return _common._order_run(_G, args, rows, lambda r, did: _order_one(r, did, True),
                              min(args.workers, 4), look=(unread, leftovers))


def _shown_in_irfanview(jxl_path) -> bool:
    """IrfanView's own look at the first bytes (_irfanview_sees), for a file
    with more than one Exif box; False when it cannot be read."""
    try:
        with open(jxl_path, "rb") as f:
            return _common._irfanview_sees(f.read(_common._IRFANVIEW_HEAD))
    except OSError:
        return False


def _refresh_explorer_thumbnails(files, workers: int, dry_run: bool) -> int:
    """Write, renew or remove Explorer thumbnails in existing JXLs, in place.
    Returns the number of errors."""
    _what = {"auto": ("every file: jxl-thumb is installed" if _jxl_thumb_installed()
                      else "lossless files: jxl-thumb is not installed"),
             "on": "every file", "off": "removing them",
             "keep": "left as they are, only the camera data for IrfanView"}
    logger.info(f"Explorer thumbnails ({EXPLORER_THUMBNAIL}: {_what[EXPLORER_THUMBNAIL]}) "
                f"for {len(files)} JXL(s){' — DRY RUN' if dry_run else ''}")
    counts = {"written": 0, "removed": 0, "reordered": 0, "current": 0, "skipped": 0,
              "error": 0}
    camera = 0          # files whose EXIF was put where IrfanView reads it
    if not dry_run:
        _sweep_orphan_temps(files)
    t0 = time.time()
    lock = threading.Lock()

    def work(f):
        nonlocal camera
        try:
            status, detail = _refresh_one_thumbnail(f, dry_run)
        except Exception as e:
            status, detail = "error", str(e)
        with lock:
            counts[status] += 1
            camera += status != "error" and _CAMERA_PUT in detail
            done = sum(counts.values())
            left = (time.time() - t0) / done * (len(files) - done)
            msg = (f"[{done}/{len(files)}] "
                   f"{'WOULD TRY' if dry_run and status == 'written' else status.upper()}"
                   f"{' (' + detail + ')' if detail else ''} | {f.name}"
                   f"{f'  ~{left / 60:.0f} min left' if done % 25 == 0 and left > 60 else ''}")
            (logger.error if status == "error" else logger.info)(msg)

    with ThreadPoolExecutor(max_workers=max(1, min(workers, 4))) as pool:
        _futs = [pool.submit(work, f) for f in files]
        try:
            for _f in _as_completed(_futs):
                _f.result()
        except BaseException:
            # What list(pool.map(...)) did when it was left: the queued files
            # are not started (a Ctrl+C here stops the mode; the pool's exit
            # waited for every one of them).
            pool.shutdown(wait=False, cancel_futures=True)
            raise
    # A-124: a dry run cannot know which small files the real run skips
    # ("decodes fast without one"), so it says "would try", not "written".
    _written = (f"{counts['written']} would be tried (the real run skips a file too "
                f"small to need one)" if dry_run else f"{counts['written']} written")
    logger.info(f"Explorer thumbnails: {_written}, {counts['removed']} removed, "
                f"{counts['current']} already current, {counts['skipped']} skipped, "
                + (f"{counts['reordered']} only rearranged, " if counts["reordered"] else "")
                + f"{counts['error']} error(s)")
    if camera:
        logger.info(f"Camera data for IrfanView: {camera} file(s) "
                    f"{'would be put in order' if dry_run else 'put in order'}")
    return counts["error"]


# ---------------------------------------------------------------------------
def build_parser():
    """The command line (--flags only; main() validates and applies them).
    Its own function so the wrapper can check an expert flag against it
    (parse_known_args) before a run, and a test can compare it with the
    documentation."""
    parser = argparse.ArgumentParser(
        description="Batch JXL -> JXL recompressor (smaller archives, same metadata)",
        allow_abbrev=False)     # a shortened flag is an error (v2.30.0)
    parser.add_argument("--version", action="version",
                        version=f"{TOOLKIT_NAME} {TOOLKIT_VERSION}")
    parser.add_argument("input", type=Path, nargs="?", help="Input JXL file or root folder")
    parser.add_argument("output", nargs="?", type=Path,
                        help="Output folder (modes 0 and 2 only)")
    parser.add_argument("--mode", type=int, default=0, choices=[0, 1, 2, 3, 4, 5, 6, 7, 8],
                        help="Output folder mode (0-8, same semantics as the other scripts; "
                             "8 and 0-without-output REPLACE the source JXL in place)")
    parser.add_argument("--workers", type=int, default=min(os.cpu_count() or 4, 16),
                        help="Parallel workers (default: min(CPU, 16))")
    parser.add_argument("--overwrite", action="store_true", help="Always recompress")
    parser.add_argument("--sync", action="store_true",
                        help="Recompress only when the source JXL is newer than the output")
    parser.add_argument("--distance", type=float, default=None,
                        help="Target JXL distance 0-25 (default: CJXL_DISTANCE setting, 1.0)")
    parser.add_argument("--effort", type=int, default=None, choices=range(1, 11),
                        help="cjxl effort 1-10 (default: CJXL_EFFORT setting, 7)")
    parser.add_argument("--buffering", type=int, default=None, choices=[0, 1, 2, 3],
                        help="[libjxl >= 0.12] encoder buffering level")
    parser.add_argument("--on-downgrade", dest="on_downgrade", default=None,
                        choices=["ask", "copy", "skip", "convert"],
                        help="Requested d/e cannot gain anything (same or lower distance "
                             "than an already-lossy source): ask/copy/skip/convert "
                             "(default: ON_DOWNGRADE setting, 'ask')")
    parser.add_argument("--on-regeneration", dest="on_regeneration", default=None,
                        choices=["ask", "copy", "skip", "convert"],
                        help="Source already carries a lossy generation (gen >= 2 — "
                             "encoder outputs are born at gen=1, so the first "
                             "recompression is expected) and this request adds "
                             "another one (each adds ~0.2-0.6 dB of loss on top of "
                             "the byte savings, measured — and the nominal d no "
                             "longer describes quality): ask/copy/skip/convert "
                             "(default: ON_REGENERATION setting, 'ask')")
    parser.add_argument("--on-unknown", dest="on_unknown", default=None,
                        choices=["ask", "copy", "skip", "convert"],
                        help="File carries no cjxl d=/e= record: ask/copy/skip/convert "
                             "(default: ON_UNKNOWN setting, 'convert')")
    parser.add_argument("--on-scan", dest="on_scan", default=None,
                        choices=["ask", "copy", "skip", "convert"],
                        help="A film scan would be re-encoded lossy: ask/copy/skip/convert "
                             "(default: ON_SCAN setting, 'copy'). Derivatives and "
                             "lossless requests are never affected")
    parser.add_argument("--scan-scope", dest="scan_scope", default=None,
                        choices=["all", "raw"],
                        help="Which film scans --on-scan protects: all (default) or raw")
    parser.add_argument("--jbrd-policy", dest="jbrd_policy", default=None,
                        choices=["copy", "skip", "convert"],
                        help="JXLs with a jbrd box (JPEG bit-exact recoverable): "
                             "copy/skip/convert (default: JBRD_POLICY setting, 'copy')")
    parser.add_argument("--no-keep-smaller", dest="no_keep_smaller", action="store_true",
                        help="Keep the re-encoded file even when it is not smaller "
                             "than the source (default: fall back to a verbatim copy)")
    _rd = parser.add_mutually_exclusive_group()
    _rd.add_argument("--rederive-on-encode-change", dest="rederive_on_encode_change",
                     action="store_const", const=True, default=None,
                     help="Derivatives: re-derive an existing output whose recorded "
                          "distance/effort differ from this run's (default: "
                          "REDERIVE_ON_ENCODE_CHANGE setting, True)")
    _rd.add_argument("--no-rederive-on-encode-change", dest="rederive_on_encode_change",
                     action="store_const", const=False,
                     help="Derivatives: re-derive only when the colour/size/"
                          "sharpening recipe changes, never for distance/effort")
    _rl = parser.add_mutually_exclusive_group()
    _rl.add_argument("--rederive-on-lower-effort", dest="rederive_on_lower_effort",
                     action="store_const", const=True, default=None,
                     help="Derivatives: also re-derive when this run's effort is "
                          "LOWER than the recorded one at the same distance "
                          "(default: REDERIVE_ON_LOWER_EFFORT setting, False)")
    _rl.add_argument("--no-rederive-on-lower-effort", dest="rederive_on_lower_effort",
                     action="store_const", const=False,
                     help="Derivatives: keep an existing derivative encoded at a "
                          "higher effort than this run's at the same distance")
    parser.add_argument("--exiftool-ignore-minor", action="store_true",
                        help="Recompress a JXL whose maker notes exiftool cannot parse "
                             "(an old phone's JPEG, say): by default such a file is an "
                             "ERROR, because exiftool refuses to write the new file. With "
                             "this, exiftool runs with -m and carries that block over AS "
                             "IT IS, without checking it; the rest of the metadata is "
                             "copied as usual. Refused together with --delete-source and "
                             "in place. Same as EXIFTOOL_IGNORE_MINOR = True.")
    parser.add_argument("--output-icc", type=str, default=None,
                        help="Write a colour-converted DERIVATIVE: sRGB, AdobeRGB, or a "
                             "path to an RGB .icc file. 16-bit, converted from the "
                             "source's own profile (relative colorimetric + BPC). "
                             "Never in place, never with --delete-source.")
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
    parser.add_argument("--rename-from", type=str, default="",
                        help="Replace this text in each output file name (literal, "
                             "case-sensitive, first occurrence, extension untouched)")
    parser.add_argument("--rename-to", type=str, default="",
                        help="Replacement for --rename-from (may be empty)")
    parser.add_argument("--keep-folders", action="store_true",
                        help=_common.KEEP_FOLDERS_HELP)
    parser.add_argument("--encode-tag", dest="encode_tag", default=None,
                        choices=["history", "comment", "title", "xmp", "software", "off"],
                        help="The new cjxl d=/e= always goes to xmpMM:History; a visible copy: "
                             "history (default: none), comment, title, software; xmp = "
                             "history; off = record nothing (default: ENCODE_TAG_MODE)")
    parser.add_argument("--delete-source", action="store_true",
                        help="Delete each source JXL after its output is verified at "
                             "its final path (copies: MD5-matched)")
    parser.add_argument("--delete-skipped", action="store_true",
                        help="Also delete sources whose output already existed (finish "
                             "an interrupted archive)")
    parser.add_argument("--verify-roundtrip", action="store_true",
                        help="Decode both sides and compare pixels before deleting "
                             "(pixel-exact for lossless->lossless)")
    parser.add_argument("--delete-confirm-off", action="store_true",
                        help="Skip the interactive delete confirmation (the wrapper "
                             "charges its own and passes this)")
    parser.add_argument("--provenance", default=None, choices=["path", "content"],
                        help="How an existing output is matched to the source replacing "
                             "it. Every run refuses to overwrite an output whose markers "
                             "name a DIFFERENT origin; with --delete-source in a "
                             "collapsing mode every existing output must also match. "
                             "path (default) compares the recorded location; content "
                             "also accepts matching source bytes (moved folders)")
    parser.add_argument("--no-overwrite-guard", action="store_true",
                        help="Allow overwriting an existing output whose provenance "
                             "marker names a DIFFERENT source (a renamed or moved "
                             "folder, or another photo with the same name). Each such "
                             "overwrite is logged. For libraries whose sources are "
                             "never deleted; refused together with --delete-source. "
                             "Same as OVERWRITE_GUARD = False.")
    parser.add_argument("--undated-other-scene", choices=["refuse", "replace"], default=None,
                        help="Only in a run that deletes its sources, and only "
                             "where no camera wrote the capture time of both the file and "
                             "the output it would write over (scans: no time, or one given "
                             "to the roll). When it is not proven that the two hold the same photo "
                             "(the same bytes, the same picture, or one made from the other), "
                             "refuse (default) keeps both files and the run ends with exit "
                             "code 1; replace writes over the older one and names it in the "
                             "log. Two different capture times are never replaced so. "
                             "Same as UNDATED_OTHER_SCENE.")
    parser.add_argument("--staging", type=str, default=None,
                        help="Staging directory (fast SSD); overrides the TEMP2_DIR setting")
    parser.add_argument("--clean-staging", action="store_true",
                        help="Sweep staging leftovers older than 1h before the run")
    parser.add_argument("--no-preflight", action="store_true",
                        help="Skip the advisory free-space check")
    parser.add_argument("--export-marker", type=str, default=None,
                        help="Export marker folder name for modes 6/7 (default: _EXPORT)")
    parser.add_argument("--export-subfolder", type=str, default=None,
                        help="Mode 7: only files under EXPORT_MARKER/<subfolder>")
    parser.add_argument("--export-jxl-folder", type=str, default=None,
                        help="[Modes 6/7] Output folder created under the export marker "
                             "(default: script setting EXPORT_JXL_FOLDER, '16B_JXL_small'). "
                             "Overrides EXPORT_JXL_FOLDER.")
    parser.add_argument("--links", metavar="FILE", default=None, help=_common.LINKS_HELP)
    parser.add_argument("--link", nargs=3, action=_common._LinkAnswer, default=None,
                        metavar=("leave", "LINK", "PLACE"), help=_common.LINK_HELP)
    parser.add_argument("--dry-run", action="store_true",
                        help="Simulate: no files written, copied, replaced or deleted")
    parser.add_argument("--explorer-thumbnail", choices=["auto", "on", "off", "keep"],
                        default=None,
                        help="A small sRGB JPEG of the image stored in the output JXL, "
                             "shown by jxl-thumb in Windows Explorer: auto = lossless "
                             "outputs only (default), on = every output, off = none "
                             "(EXPLORER_THUMBNAIL). keep, with "
                             "--refresh-explorer-thumbnails only: leave them as they are")
    parser.add_argument("--refresh-explorer-thumbnails", action="store_true",
                        help="Re-encode nothing: write or renew the Explorer thumbnail of "
                             "the JXLs this --mode would take as sources, in place (with "
                             "--explorer-thumbnail off: remove them; keep: leave them), "
                             "and put the EXIF where IrfanView reads it. The modified date of "
                             "each file is kept, so sync runs are not fooled")
    # For a program (AGENTS.md; the shapes stand above ORDER_LIST_KIND, common).
    parser.add_argument("--answer", metavar="OUT", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--only", metavar="LIST", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--quick", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--summary-json", action="store_true",
                        help="Print one machine-readable line at the end, ##JXLSUM## {...}, "
                             "for a program to read (the wizard's folder list reads it)")
    return parser


_work_dir_problem = _common._work_dir_problem
_percent_temp_problem = _common._percent_temp_problem
_work_dir_in_input_problem = _common._work_dir_in_input_problem
_long_temp_problem = _common._long_temp_problem


def _configure_run(parser, args):
    """The configuration step of main(), moved here unchanged (refactor plan 261113, A3):
    the flags into the run's settings, the command-line checks, the log and the
    tools. The run state reset before it stays in main()."""
    global ALLOW_UPSCALE, CJXL_BUFFERING, CJXL_DISTANCE, CJXL_EFFORT, DELETE_CONFIRM
    global DELETE_SKIPPED, DELETE_SOURCE, DERIVATIVE, ENCODE_TAG_MODE, EXPLORER_THUMBNAIL
    global EXPORT_JXL_FOLDER, EXPORT_JXL_SUBFOLDER, EXPORT_MARKER, JBRD_POLICY
    global KEEP_SMALLER, ON_DOWNGRADE, ON_REGENERATION, ON_SCAN, ON_UNKNOWN, OUTPUT_ICC
    global OVERWRITE, OVERWRITE_GUARD, PROVENANCE_CHECK, REDERIVE_ON_ENCODE_CHANGE
    global REDERIVE_ON_LOWER_EFFORT, RESIZE_MODE, RESIZE_VALUE, SCAN_SCOPE, SHARPEN
    global SHARPEN_GAIN, SHARPEN_SIGMA, SHARPEN_THRESHOLD, TEMP2_DIR, _VERIFY_TYPED
    global _DERIVED_LABEL, _OUTPUT_ICC_BYTES, _OUTPUT_ICC_LABEL, _OUTPUT_ICC_PATH
    global _SRGB_ICC_PATH, EXIFTOOL_IGNORE_MINOR
    if args.input is None:
        parser.error("input is required")

    if not args.input.exists():
        # Same treatment as the other three scripts: without it a typo'd preset
        # path rglobbed into 0 files, printed "No JXL files found." and exited 0
        # — an unattended run reported success for nothing.
        parser.error(f"input path does not exist: {args.input}")

    if args.workers < 1:
        parser.error("--workers must be >= 1")

    # Apply CLI over the script settings.
    if args.distance is not None:
        if not 0.0 <= args.distance <= 25.0:
            parser.error("--distance must be between 0 and 25")
        CJXL_DISTANCE = args.distance
    if args.effort is not None:
        CJXL_EFFORT = args.effort
    if args.buffering is not None:
        CJXL_BUFFERING = args.buffering
    if args.on_downgrade is not None:
        ON_DOWNGRADE = args.on_downgrade
    if args.on_regeneration is not None:
        ON_REGENERATION = args.on_regeneration
    if args.on_unknown is not None:
        ON_UNKNOWN = args.on_unknown
    if args.on_scan is not None:
        ON_SCAN = args.on_scan
    if args.scan_scope is not None:
        SCAN_SCOPE = args.scan_scope
    if args.jbrd_policy is not None:
        JBRD_POLICY = args.jbrd_policy
    if args.no_keep_smaller:
        KEEP_SMALLER = False
    if args.rederive_on_encode_change is not None:
        REDERIVE_ON_ENCODE_CHANGE = args.rederive_on_encode_change
    if args.rederive_on_lower_effort is not None:
        REDERIVE_ON_LOWER_EFFORT = args.rederive_on_lower_effort
    if args.output_icc is not None:
        OUTPUT_ICC = args.output_icc.strip() or None
    if args.encode_tag is not None:
        ENCODE_TAG_MODE = args.encode_tag
    ENCODE_TAG_MODE = _encode_tag_mode()   # "xmp" = "history"
    if args.provenance is not None:
        PROVENANCE_CHECK = args.provenance
    if args.no_overwrite_guard:
        OVERWRITE_GUARD = False
    _common._set_undated(_G, parser, args)
    if args.export_marker is not None:
        # `is not None`, mirroring --export-subfolder: `if args.export_marker:`
        # treated --export-marker "" (an explicit "export NOTHING here") as
        # absent and silently kept the default marker instead.
        EXPORT_MARKER = args.export_marker
    if args.export_subfolder is not None:
        EXPORT_JXL_SUBFOLDER = args.export_subfolder
    if args.export_jxl_folder is not None:
        EXPORT_JXL_FOLDER = args.export_jxl_folder.strip()
    if args.explorer_thumbnail is not None:
        EXPLORER_THUMBNAIL = args.explorer_thumbnail
    if args.explorer_thumbnail == "keep" and not args.refresh_explorer_thumbnails:
        parser.error("--explorer-thumbnail keep goes with --refresh-explorer-thumbnails only")
    if EXPLORER_THUMBNAIL not in ("auto", "on", "off") and args.explorer_thumbnail != "keep":
        parser.error(f"EXPLORER_THUMBNAIL = {EXPLORER_THUMBNAIL!r}: use 'auto', 'on' or 'off'")
    if args.refresh_explorer_thumbnails:
        _conflicts = [flag for flag, on in (
            ("output", args.output is not None), ("--delete-source", args.delete_source),
            ("--output-icc", args.output_icc is not None),
            ("--resize-*", any(getattr(args, a, None) is not None for a in
                               ("resize_long", "resize_short", "resize_percent"))),
            ("--sharpen", getattr(args, "sharpen", None) not in (None, "none"))) if on]
        if _conflicts:
            parser.error(f"--refresh-explorer-thumbnails edits existing files in place and "
                         f"encodes nothing: it cannot be combined with {', '.join(_conflicts)}")
    _common._order_words(parser, args, "refresh_explorer_thumbnails")
    if args.answer is not None:
        # (A list that allows no small pictures: each file is done with "keep", _order_one.)
        if EXPLORER_THUMBNAIL == "off" and not args.quick and (
                args.only is None or any("picture" in r.may for r in args.only)):
            parser.error("--answer: small pictures are not removed for a program; use "
                         "--explorer-thumbnail keep, auto or on")
        if EXPLORER_THUMBNAIL == "keep" and args.only is not None and any(
                "picture" in r.may for r in args.only):
            parser.error("--only: the list allows small pictures, and --explorer-thumbnail "
                         "keep does not")
        args.answer = os.path.abspath(args.answer)
        _why = _common._answer_file_problem(
            args.answer, _common.ORDER_QUICK_KIND if args.quick else _common.ORDER_ANSWER_KIND)
        if _why:
            parser.error(f"--answer: {_why}")

    if args.mode in (6, 7):
        _why = _validate_export_folder_name(EXPORT_JXL_FOLDER, EXPORT_MARKER,
                                            EXPORT_JXL_SUBFOLDER if args.mode == 7 else "")
        if _why:
            parser.error(f"--export-jxl-folder: {_why}")
    if args.sync:
        OVERWRITE = "smart"
    elif args.overwrite:
        OVERWRITE = True
    if args.delete_source:
        DELETE_SOURCE = True
    _why = _common._aside_input_problem(
        args.input, DELETE_SOURCE, output=args.output, replaces=args.input.is_file() and (
            args.mode == 8 or args.refresh_explorer_thumbnails or args.mode in (0, 2) and (
                args.output is None or _common._real_key(args.output) == _common._real_key(
                    args.input.parent))))
    if _why:
        parser.error(_why)
    if args.keep_folders:
        _why = _common._keep_folders_problem(args.mode, args.input, args.output, DELETE_SOURCE)
        if _why:
            parser.error(_why)
    if not OVERWRITE_GUARD and DELETE_SOURCE:
        # setup_logger() runs below: print, like the neighbouring validations.
        print("ERROR: The overwrite guard is off (--no-overwrite-guard or "
              "OVERWRITE_GUARD = False) and this run deletes sources "
              "(--delete-source). That combination can overwrite the only "
              "copy of another photo and then delete the file that could "
              "rebuild it, so it is refused. Turn the guard back on for "
              "delete runs.")
        sys.exit(2)
    if args.exiftool_ignore_minor:
        EXIFTOOL_IGNORE_MINOR = True
    # -m lets exiftool write metadata it could not check: never behind a
    # delete (D-8, like the decoder); in place is checked once the items are
    # planned (main()).
    if EXIFTOOL_IGNORE_MINOR and DELETE_SOURCE:
        print("ERROR: exiftool is told to ignore minor errors (--exiftool-ignore-minor "
              "or EXIFTOOL_IGNORE_MINOR = True) and this run deletes sources "
              "(--delete-source). A source would be deleted behind a JXL whose maker "
              "notes nobody checked, so the combination is refused. Recompress "
              "without the delete, look at those files, then delete.")
        sys.exit(2)
    if args.delete_confirm_off:
        DELETE_CONFIRM = False
    # --verify-roundtrip checks every re-encode of the run; the setting
    # VERIFY_ROUNDTRIP alone only what deletes or replaces (_verify_wanted).
    _VERIFY_TYPED = bool(args.verify_roundtrip)
    if args.delete_skipped:
        DELETE_SKIPPED = True
    if DELETE_SKIPPED and not DELETE_SOURCE:
        # Same rule as the other three scripts: this flag only WIDENS what
        # --delete-source deletes. Armed alone it used to delete
        # already-archived sources with no confirmation and no provenance
        # check — a same-named output from a DIFFERENT photo was enough to
        # get the only copy of a source destroyed, silently and with exit 0.
        # Now it does nothing, said out loud.
        print("WARNING: --delete-skipped has no effect without --delete-source: it only "
              "widens which sources the deletion covers. Nothing will be deleted.")
        DELETE_SKIPPED = False
    # (No "--provenance has no effect without --delete-source" warning any
    # more: since the 2026-10-08 audit every run that overwrites an existing
    # output checks its provenance first — _foreign_overwrite_refusals — and
    # this script's default is the smart sync, which does overwrite.)

    if OUTPUT_ICC:
        try:
            _OUTPUT_ICC_LABEL, _OUTPUT_ICC_BYTES = _resolve_output_icc(OUTPUT_ICC)
        except ValueError as e:
            parser.error(str(e))
        if _icc_a2b_only(_OUTPUT_ICC_BYTES):
            # An input (scanner/camera) profile with A2B tables and no B2A:
            # converting INTO it falls back to its matrix/TRC, which is not the
            # inverse of A2B0 — the derivative's colours would be wrong.
            parser.error(f"--output-icc {OUTPUT_ICC}: this profile has A2B tables "
                         f"but no B2A (an input/scanner profile), so nothing can be "
                         f"converted INTO it faithfully — pick an output/working "
                         f"space profile (sRGB, AdobeRGB, ProPhoto, ...)")

    # --resize-*/--sharpen: resolve to module globals (mutual exclusion is
    # charged by argparse itself; the positivity checks exit 2 like the other
    # argument errors).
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
    SHARPEN_SIGMA = args.sharpen_sigma
    SHARPEN_GAIN = args.sharpen_gain
    SHARPEN_THRESHOLD = args.sharpen_threshold
    if SHARPEN == "none" and any(v is not None for v in
                                 (args.sharpen_sigma, args.sharpen_gain,
                                  args.sharpen_threshold)):
        print("WARNING: --sharpen-sigma/--sharpen-gain/--sharpen-threshold have no "
              "effect without --sharpen screen|print.")

    # A derivative is any pixel-shaping output: colour conversion, resize or
    # sharpening. Every invariant below keys off this, not off --output-icc.
    DERIVATIVE = bool(OUTPUT_ICC or RESIZE_MODE or SHARPEN != "none")
    _DERIVED_LABEL = _derived_label(_OUTPUT_ICC_LABEL, RESIZE_MODE, RESIZE_VALUE,
                                    ALLOW_UPSCALE, SHARPEN)
    _der_what = "--output-icc" if OUTPUT_ICC else "--resize-*/--sharpen"

    # A lone --delete-skipped deletes nothing (the warning above): never
    # refused for it (rc8, Fable's S3).
    if DERIVATIVE and DELETE_SOURCE:
        parser.error(f"{_der_what} writes a derivative, it never replaces or deletes "
                     f"the source: drop --delete-source")
    if DERIVATIVE and _VERIFY_TYPED:
        parser.error("--verify-roundtrip compares pixels with the source and cannot "
                     "apply to a derivative")
    if DERIVATIVE and args.mode == 8:
        parser.error(f"{_der_what} cannot run in mode 8 (in place): pick a mode that "
                     f"writes to another folder (1-7)")

    if args.rename_to and not args.rename_from:
        parser.error("--rename-to needs --rename-from")
    if any(c in (args.rename_from + args.rename_to) for c in '/\\:*?"<>|'):
        parser.error("--rename-from/--rename-to must not contain path characters")

    # A DRY RUN validates without CREATING: a simulation that leaves two new
    # folders on disk is not a simulation. It never writes into the staging
    # folder, so an existing path is enough there; TEMP_DIR it does use (the
    # planning reads' argfiles), so that one must exist (_work_dir_problem).
    def _check_dir(path, label, dry_run_uses_it=False):
        _why = _work_dir_problem(path, label, args.dry_run, dry_run_uses_it)
        if _why:
            parser.error(_why)

    # A-088: the staging folder or TEMP_DIR inside the input tree, before
    # either is made below.
    _why = _work_dir_in_input_problem(
        args.input, ("the staging folder", args.staging or TEMP2_DIR), ("TEMP_DIR", TEMP_DIR))
    if _why:
        parser.error(_why)
    _check_dir(TEMP_DIR, "TEMP_DIR", dry_run_uses_it=True)
    # A '%' in the temp folder: ExifTool cannot keep its own files there.
    _why = _percent_temp_problem(TEMP_DIR)
    if _why:
        parser.error(_why)
    _check_dir(args.staging, "staging directory")
    # The script-set staging path (the TEMP2_DIR constant at the top of this
    # file) never goes through --staging's validation: an invalid or
    # unwritable value used to crash mid-run at staging_dir.mkdir with a raw
    # traceback. Empty/None means staging is disabled — nothing to check.
    # (args.staging, validated just above, replaces TEMP2_DIR below, so this
    # only ever sees the script-set value.)
    if TEMP2_DIR:
        _check_dir(TEMP2_DIR, "TEMP2_DIR (staging)")

    log_file = setup_logger()
    _reset_abort()
    _source_identity.clear()
    # Same placement as the encoder (#431): the progress counter is per-run
    # state and _reset_abort is kept as the delete-stats-only helper, so the
    # zeroing lives here. Without it a second in-process run showed [N+1/total].
    _counter["done"] = 0
    _floor = _min_effective_distance(_get_cjxl_cmd() or "cjxl")
    _warn_distance_clamp(CJXL_DISTANCE, _floor,
                         known=_common._floor_known(_get_cjxl_cmd() or "cjxl"))

    if DERIVATIVE:
        # The buffering cjxl actually receives: below 0.12 the flag is dropped.
        _DERIVED_LABEL += _encode_suffix(
            CJXL_DISTANCE, CJXL_EFFORT, _floor,
            CJXL_BUFFERING if _cjxl_buffering_flag() else None)

    if args.export_jxl_folder is not None and args.mode not in (6, 7):
        logger.warning(f"--export-jxl-folder only applies to modes 6/7 — ignored in "
                       f"mode {args.mode}.")

    if args.staging:
        TEMP2_DIR = Path(args.staging)

    # Tool checks. A dry run needs none of them — it only plans.
    if not args.dry_run:
        # exiftool resolves through _get_exiftool_cmd(), like the other three
        # scripts: the stock Windows download ships as exiftool(-k).exe /
        # exiftool-k, which a bare which("exiftool") misses and made the
        # script refuse to run with the tool very much present.
        missing = [name for name in ("cjxl", "exiftool")
                   if shutil.which(_get_exiftool_cmd() if name == "exiftool"
                                   else name) is None]
        if missing:
            logger.error(f"Missing required tool(s): {', '.join(missing)} — see README "
                         f"(libjxl and exiftool must be on PATH, or chosen with "
                         f"{_common._setup_command()})")
            sys.exit(1)
        if _get_cjxl_cmd() is None:
            logger.error(f"cjxl not found on PATH — see README, or choose a copy: "
                         f"{_common._setup_command()}")
            sys.exit(1)
        if _VERIFY_TYPED:
            if shutil.which("djxl") is None:
                logger.error("--verify-roundtrip needs djxl on PATH")
                sys.exit(1)
            try:
                import numpy  # noqa: F401
                import imagecodecs  # noqa: F401
            except ImportError as e:
                logger.error(f"--verify-roundtrip needs numpy and imagecodecs ({e})")
                sys.exit(1)
        if DERIVATIVE:
            missing_icc = [t for t in ("djxl", "magick") if shutil.which(t) is None]
            if missing_icc:
                logger.error(f"{_der_what} needs {', '.join(missing_icc)} on PATH "
                             f"(djxl decodes the master, ImageMagick shapes it)")
                sys.exit(1)
            # The target profile and the sRGB fallback of A3 live in files for
            # magick; written once per run, removed at exit.
            _icc_dir = _common._new_folder_in(TEMP_DIR or tempfile.gettempdir(), "jxlrec_icc_")
            atexit.register(shutil.rmtree, str(_icc_dir), True)
            if OUTPUT_ICC:
                _OUTPUT_ICC_PATH = _icc_dir / f"target_{_OUTPUT_ICC_LABEL}.icc"
                _OUTPUT_ICC_PATH.write_bytes(_OUTPUT_ICC_BYTES)
            try:
                _srgb_bytes = _generated_srgb_icc()
            except ImportError:
                logger.error("derivatives need Pillow: the sRGB profile assigned to "
                             "sources that decode without one comes from Pillow "
                             "(pip install pillow)")
                sys.exit(1)
            _SRGB_ICC_PATH = _icc_dir / "srgb.icc"
            _SRGB_ICC_PATH.write_bytes(_srgb_bytes)

    if DERIVATIVE:
        KEEP_SMALLER = False
        logger.info("keep-smaller disabled: a verbatim copy would not be the "
                    "requested derivative")
    if not DERIVATIVE and args.rederive_on_encode_change is not None:
        logger.warning("--rederive-on-encode-change/--no-rederive-on-encode-change "
                       "only apply to derivatives (--output-icc/--resize-*/--sharpen) "
                       "— ignored")
    if not DERIVATIVE and args.rederive_on_lower_effort is not None:
        logger.warning("--rederive-on-lower-effort/--no-rederive-on-lower-effort "
                       "only apply to derivatives (--output-icc/--resize-*/--sharpen) "
                       "— ignored")
    elif (DERIVATIVE and args.rederive_on_lower_effort and not REDERIVE_ON_ENCODE_CHANGE):
        logger.warning("--rederive-on-lower-effort has no effect while re-deriving "
                       "on distance/effort change is off")
    return log_file, _floor, _der_what


def _find_sources(args, drop_derivatives=True):
    """Which JXLs this run takes and their input root, per mode: moved out of
    main() unchanged (refactor plan 261113, A3). One place that answers
    "which files", for the wrapper to ask later (C1). drop_derivatives=False
    keeps the modes 6/7 derivatives (#602) without reading their markers: the
    wrapper's collision scan checks only the files that collide."""
    keep = _drop_derivative_inputs if drop_derivatives else (lambda files: files)
    single_file = args.input.is_file()
    _common._links_begin(_G, args)
    if single_file:
        if args.input.suffix.lower() not in JXL_EXTS:
            logger.error(f"Not a JXL file: {args.input}")
            sys.exit(1)
        files = [args.input]
    elif args.mode in (0, 1):
        files = find_files_mode0(args.input)
    elif args.mode == 6:
        files = keep(find_jxls_mode6(args.input))
    elif args.mode == 7:
        files = find_jxls_mode7(args.input)
        if not EXPORT_JXL_SUBFOLDER:
            files = keep(files)
    else:
        files = find_jxls_recursive(args.input)
    files, = _common._links_settle(
        _G, [(files, lambda f: _planned_output(f, args, rename=False))],
        lambda f: _takes_name(f, args),
        in_place=bool(getattr(args, "refresh_explorer_thumbnails", False)))
    return single_file, files, _input_root(args, single_file)


def _takes_name(f: Path, args) -> bool:
    """Would modes 6 and 7 take a JXL of this name, were it there? For what lies behind a link."""
    return (_common._takes_jxl_name(_G, f, args)
            and _planned_output(f, args, rename=False) is not None
            and not _common._of_tiff_workflow(_G, f, args.input)
            and not _is_own_output_path([p.lower() for p in
                                         f.relative_to(args.input).parts[:-1]]))


def _input_root(args, single_file: bool):
    """The folder the run's sources are resolved against: the input, or a
    single JXL's own folder."""
    return args.input.parent if single_file else args.input


def _output_root(args, single_file: bool):
    """The output positional where the mode honours it (modes 0/2; a single
    JXL in every mode but 1), else None: moved out of main() so main() and
    _planned_output read one answer."""
    if single_file:
        if args.mode == 1:
            return None
        return args.output
    return args.output if args.mode in (0, 2) else None


def _renamed_output(final_path: Path, args) -> Path:
    """--rename-from/--rename-to applied to a planned output's file name
    (_apply_rename: the stem only, first occurrence)."""
    if not args.rename_from:
        return final_path
    return final_path.with_name(_apply_rename(final_path.name, args.rename_from,
                                              args.rename_to))


def _planned_output(f: Path, args, rename: bool = True):
    """Where a run with these arguments writes f's output, or None when the
    mode leaves f out (outside the export marker or the mode-7 subfolder).
    `rename=False` is the path before --rename-from: main() checks the
    rename's refusals against it (in place, empty name) and then applies
    _renamed_output, the step `rename=True` takes here. One answer for
    main() and the wrapper's collision scan (refactor C1). Needs args.input,
    args.output, args.mode, args.rename_from and args.rename_to; the marker
    and folder settings are this module's globals. An invalid mode raises
    ValueError (resolve_output)."""
    single_file = args.input.is_file()
    input_root = _input_root(args, single_file)
    output_root = _output_root(args, single_file)
    if args.mode == 0:
        if output_root is not None:
            final_path = output_root / f.name
        else:
            final_path = f                       # in place
    elif args.mode == 1:
        final_path = f.parent / CONVERTED_JXL_FOLDER / f.name
    elif args.mode == 2:
        # Without an explicit output folder, default to a SUBFOLDER: input
        # and output share the .jxl extension here, so flattening into the
        # input root would land root-level files on top of themselves.
        final_path = (_common._kept_root(f, args, single_file) if output_root
                      else input_root / CONVERTED_JXL_FOLDER) / f.name
    else:
        final_path = resolve_output(f, args.mode, input_root, single_file)
        if final_path is None:
            return None                          # outside the marker/subfolder
    return _renamed_output(final_path, args) if rename else final_path


def _planned_sources(args, read_markers=True) -> list:
    """The JXLs a run with these arguments takes (_find_sources, derivatives
    left out in modes 6/7 as the run does, #602): what the wrapper counts and
    scans before a run, asking this script instead of copying its rules
    (refactor C1). Needs args.input, args.output and args.mode; the marker and
    folder settings are this module's globals. read_markers=False keeps the
    derivatives without reading every file's markers (the wrapper's
    collision scan checks only the files that collide)."""
    return list(_find_sources(args, drop_derivatives=read_markers)[1])


def _planned_pairs(args, read_markers=True) -> list:
    """(JXL, its output, renamed) for each JXL _planned_sources gives, the
    ones the mode leaves out dropped: what the wrapper's collision scan asks
    (refactor C1)."""
    pairs = []
    for f in _planned_sources(args, read_markers):
        out = _planned_output(f, args)
        if out is not None:
            pairs.append((f, out))
    return pairs


def main():
    global EXPLORER_THUMBNAIL
    global _gen_divergence_logged, _error_details
    global _OUTPUT_ICC_LABEL, _OUTPUT_ICC_BYTES, _OUTPUT_ICC_PATH, _SRGB_ICC_PATH
    global _FORCE_REDERIVE, _COLOUR_ROUTES, _COLOUR_TRANSFORMS
    global RESIZE_MODE, RESIZE_VALUE, ALLOW_UPSCALE
    global SHARPEN, SHARPEN_SIGMA, SHARPEN_GAIN, SHARPEN_THRESHOLD
    global DERIVATIVE, _DERIVED_LABEL, _VERIFY_IN_RUN
    _gen_divergence_logged = False
    _VERIFY_IN_RUN = None           # decided after the planning (decision #1)
    _error_details = {}
    _OUTPUT_ICC_LABEL = None
    _OUTPUT_ICC_BYTES = None
    _OUTPUT_ICC_PATH = None
    _SRGB_ICC_PATH = None
    _FORCE_REDERIVE = set()
    _COPIED_OVER_EXISTING.clear()
    _OVER_UNASKED.clear()
    _SKIPS.clear()
    _COLOUR_ROUTES = {"python": 0, "magick": 0}
    _COLOUR_TRANSFORMS = {}
    RESIZE_MODE = None
    RESIZE_VALUE = None
    ALLOW_UPSCALE = False
    SHARPEN = "none"
    SHARPEN_SIGMA = None
    SHARPEN_GAIN = None
    SHARPEN_THRESHOLD = None
    DERIVATIVE = False
    _DERIVED_LABEL = None

    # Every CLI-mutated, run-scoped global is reset UNCONDITIONALLY here, before
    # the flags are applied below. The assignments further down only fire when a
    # flag was passed, so a second main() in the SAME process (the test suite,
    # or anything importing this module) inherited the first run's armed state:
    # a `--delete-source --delete-confirm-off` run left DELETE_SOURCE on with no
    # confirmation for the next run, and `--staging` leaked TEMP2_DIR. The
    # encoder got exactly this reset in round 34 (#431); this is the same fix.
    # _RUN_DEFAULTS restores each global to its SCRIPT setting (captured at
    # import), so a user-edited setting survives while cross-run leakage does
    # not — in particular --staging must not erase a configured TEMP2_DIR.
    for _gname, _gvalue in _RUN_DEFAULTS.items():
        globals()[_gname] = _gvalue
    _ORIGIN_UNREAD.clear()              # per run (the delete gate, W3)
    _UNOPENABLE_NAMES_SAID.clear()      # per run (A-098)
    _CODESUM_NONE.clear()               # per run (round 115)
    _METADATA_LEFT_OUT.clear()
    _reset_not_perfect()
    _METADATA_LEFT_OUT_FILES.clear()
    _METADATA_UNEXPECTED_FILES.clear()

    _utf8_console()      # before argparse prints anything (#661)
    parser = build_parser()
    args = parser.parse_args()
    _common._absolute_io(args)      # A-066: never a relative path past here
    # A TMP of 261 characters or more: every program this run would start
    # hangs (#689), so it is refused before the first one.
    _why = _long_temp_problem()
    if _why:
        parser.error(_why)
    # The programs chosen in jxl-photo, or none at all (round 131).
    _why = _common._use_chosen_programs(Path(__file__).resolve().parent, __file__)
    if _why:
        parser.exit(2, f"ERROR: {_why}\n")

    log_file, _floor, _der_what = _configure_run(parser, args)
    if not args.dry_run:
        _warn_if_version_unknown("cjxl")     # #694
    _warn_if_temp_path_long()               # R8b: only a warning

    logger.info(f"Input: {args.input}")
    logger.info(f"Mode: {args.mode} | distance: {CJXL_DISTANCE} | effort: {CJXL_EFFORT} | "
                f"workers: {args.workers} | output ICC: {_OUTPUT_ICC_LABEL or 'keep source'}")
    if not OVERWRITE_GUARD:
        logger.warning("Overwrite guard OFF: an existing output made from another "
                       "source path is overwritten (and logged) instead of refused.")
    _common._log_undated(_G)
    if DERIVATIVE:
        logger.info(f"Derivative: {_DERIVED_LABEL} | resize: "
                    f"{_resize_label(RESIZE_MODE, RESIZE_VALUE, ALLOW_UPSCALE) or 'none'}"
                    f" | sharpen: {SHARPEN}"
                    f" | re-derive on distance/effort change: {REDERIVE_ON_ENCODE_CHANGE}"
                    f" (also on a lower effort: {REDERIVE_ON_LOWER_EFFORT})")
    logger.info(f"Policies: downgrade={ON_DOWNGRADE} | regeneration={ON_REGENERATION} | "
                f"scan={ON_SCAN}{' (raw only)' if str(SCAN_SCOPE).lower() == 'raw' else ''} | "
                f"unknown={ON_UNKNOWN} | "
                f"jbrd={JBRD_POLICY} | keep-smaller={KEEP_SMALLER}")
    # No --export-jxl-folder: the folder is the script setting, never compared
    # with a literal copy of its shipped value (AGENTS.md).
    if (OUTPUT_ICC and args.mode == 7 and args.export_jxl_folder is None
            and _OUTPUT_ICC_LABEL.lower() not in EXPORT_JXL_FOLDER.lower()):
        logger.info(f"--output-icc target '{_OUTPUT_ICC_LABEL}' is not part of the "
                    f"output folder name '{EXPORT_JXL_FOLDER}': consider "
                    f"--export-jxl-folder 16B_JXL_{_OUTPUT_ICC_LABEL} so the "
                    f"derivative folder says what colour space it holds")
    if DELETE_SOURCE:
        logger.warning("--delete-source is ARMED: source JXLs will be deleted after "
                       "their outputs are verified")
    if args.dry_run:
        logger.info("DRY RUN — nothing will be written, copied, replaced or deleted")
        if DELETE_SOURCE:
            logger.warning("  (--delete-source is ARMED in this dry run; no deletion "
                           "will actually happen, and no confirmation is charged)")

    if args.clean_staging and not args.dry_run:
        _clean_staging(TEMP2_DIR)

    if args.refresh_explorer_thumbnails and args.answer is not None:
        if (args.only is not None and any("picture" in r.may for r in args.only)
                and (shutil.which("djxl") is None or shutil.which("magick") is None)):
            logger.error("--only: small pictures need djxl and ImageMagick (magick) on PATH")
            sys.exit(1)
        sys.exit(_common._order_quick_look(_G, args) if args.quick else _order(args))

    # --- Collect files -----------------------------------------------------
    single_file, files, input_root = _find_sources(args)
    if args.refresh_explorer_thumbnails:
        _common._say_leftovers(_G, _common._every_jxl(args.input, args.mode not in (0, 1))[2])

    if not files:
        logger.warning("No JXL files found.")
        emit_summary_json(args.summary_json, ok=0, overwritten=0, skipped=0,
                          errors=0, log_file=log_file, dry_run=args.dry_run)
        sys.exit(int(_common._links_wait(_G) and not args.dry_run))
    _counter["total"] = len(files)
    logger.info(f"JXLs found: {len(files)}")

    if args.refresh_explorer_thumbnails:
        if (EXPLORER_THUMBNAIL not in ("off", "keep") and not args.dry_run
                and (shutil.which("djxl") is None or shutil.which("magick") is None)):
            logger.error("--refresh-explorer-thumbnails needs djxl and ImageMagick (magick) on PATH")
            sys.exit(1)
        n_err = _refresh_explorer_thumbnails(files, args.workers, args.dry_run)
        emit_summary_json(args.summary_json, ok=len(files) - n_err, overwritten=0,
                          skipped=0, errors=n_err, log_file=log_file, dry_run=args.dry_run)
        sys.exit(1 if n_err else 0)

    if (_explorer_thumbnail_wanted(CJXL_DISTANCE == 0) and not args.dry_run
            and (shutil.which("djxl") is None or shutil.which("magick") is None)):
        logger.warning("Explorer thumbnails need djxl and ImageMagick (magick) on PATH; "
                       "this run writes none (EXPLORER_THUMBNAIL / --explorer-thumbnail)")
        EXPLORER_THUMBNAIL = "off"
    if EXPLORER_THUMBNAIL == "auto" and CJXL_DISTANCE > 0 and _jxl_thumb_installed():
        logger.info("Explorer thumbnails: jxl-thumb is installed, so lossy outputs get "
                    "one too (EXPLORER_THUMBNAIL = auto; --explorer-thumbnail off: none)")

    # --- Plan: resolve outputs, then classify + policy per file ------------
    # (Each output's folder: _planned_output, through _output_root.)
    if args.output is not None and args.mode not in (0, 2):
        logger.warning(f"The output positional is only honored in modes 0 and 2 "
                       f"(mode {args.mode} computes its own folders) — ignoring it")

    # Mode 2 with an output that IS the input root is not "in place" — it is
    # the worst of both layouts: mode 2 is RECURSIVE and writes every output
    # FLAT by name, so root-level files are replaced in place while files
    # from subfolders are flattened into the root, mixed with the originals
    # they came from. Refuse it.
    #
    # Mode 0 is deliberately NOT refused: it is flat (never recursive), so an
    # output equal to the input is exactly an in-place run — and it is what a
    # manifest row sends, since an empty Destination cell falls back to the
    # Source. Refusing it made every mode-0 manifest entry exit 2.
    def _same_dir(a, b) -> bool:
        # The same file or folder by another name too (#577): a junction,
        # subst drive, UNC share or 8.3 name of the input is still the input.
        # A path that does not exist yet is never "the same".
        if (os.path.normcase(os.path.abspath(str(a)))
                == os.path.normcase(os.path.abspath(str(b)))):
            return True
        try:
            return os.path.samefile(str(a), str(b))
        except OSError:
            return False

    if (not single_file and args.output is not None and args.mode == 2
            and _same_dir(args.output, args.input)):
        logger.error(f"The output folder equals the input folder ({args.input}). "
                     "Mode 2 is recursive and writes flat by name: root files "
                     "would be replaced in place and files from subfolders "
                     "would land in the root, mixed with the originals. Pick a "
                     "different destination, or use mode 0 (flat) or 8 "
                     "(recursive) for a true in-place run.")
        sys.exit(2)

    items = []
    failures = []
    n_rename_missing = 0
    for f in files:
        try:
            final_path = _planned_output(f, args, rename=False)
        except ValueError as e:
            logger.error(str(e))
            sys.exit(2)
        if final_path is None:
            continue                                 # outside the marker/subfolder
        if args.rename_from:
            if _same_dir(final_path, f):
                # In place (mode 8, mode 0 without an output folder): a renamed
                # "replacement" is a NEW file beside the source — the recursive
                # scan would pick it up as a fresh input next run, and the
                # source would never be replaced. Refuse the whole run.
                logger.error("--rename-from cannot be used in place (mode 8, or mode 0 "
                             "without an output folder): the renamed file would sit "
                             "beside its source and be re-processed as a new input.")
                sys.exit(2)
            new_name = _apply_rename(final_path.name, args.rename_from, args.rename_to)
            if not os.path.splitext(new_name)[0].strip():
                logger.error(f"--rename-from/--rename-to would leave an empty file name "
                             f"for {f.name}")
                sys.exit(2)
            if new_name == final_path.name:
                n_rename_missing += 1
            final_path = _renamed_output(final_path, args)
        # abspath on both sides: an absolute output next to a relative input
        # (or the reverse) names the SAME file, and missing that made the run
        # write the re-encode straight over its own input instead of taking
        # the atomic in-place path.
        in_place = _same_dir(final_path, f)
        items.append({"src": f, "final": final_path, "in_place": in_place})

    if args.rename_from:
        logger.info(f"Filename rename: '{args.rename_from}' -> '{args.rename_to}'")
        if n_rename_missing:
            logger.warning(f"'{args.rename_from}' not found in {n_rename_missing} file "
                           f"name(s) — those keep their names")

    # A derivative is written NEXT TO the master, never over it: an in-place
    # item (mode 8, or mode 0 without an output folder) would replace the
    # source with the shaped file and destroy the master.
    # The same for -m (round 120, D-8): an in-place item replaces the only
    # copy with a file whose maker notes nobody checked.
    if EXIFTOOL_IGNORE_MINOR and any(it["in_place"] for it in items):
        logger.error("exiftool is told to ignore minor errors (--exiftool-ignore-minor or "
                     "EXIFTOOL_IGNORE_MINOR = True) and this run replaces files in place "
                     "(mode 8, or mode 0 without an output folder): the only copy would be "
                     "replaced by a file whose maker notes nobody checked, so it is "
                     "refused. Write to another folder (modes 1-7), look at those files, "
                     "then replace.")
        sys.exit(2)
    if EXIFTOOL_IGNORE_MINOR:
        logger.warning("exiftool runs with -m (--exiftool-ignore-minor): it writes past "
                       "errors it calls minor, and maker notes it cannot parse reach the "
                       "new JXL as they are, unchecked")

    if DERIVATIVE and any(it["in_place"] for it in items):
        logger.error(f"{_der_what} cannot run in place (mode 8, or mode 0 without an "
                     f"output folder): it writes a derivative, and replacing the "
                     f"source would destroy the master. Pick a mode that writes to "
                     f"another folder (1-7).")
        sys.exit(2)

    # All of them, also the ones the policies skip below.
    _common._refuse_into_aside(_G, [(it["src"], it["final"]) for it in items])

    # An output folder inside the input (2.31.1-dev11, the owner's decision
    # of 30/11): a file there that its marks prove to be the output of one of
    # this run's sources is not a source. BEFORE the up-to-date check and the
    # classification: left among the sources, an own output would be asked
    # about (ON_DOWNGRADE "ask"). In a dry run too. What cannot be proven
    # stays, and A-010's abort below names why.
    items, _own_unproven = _drop_own_outputs_from_sources(items)

    if not items:
        logger.warning("Nothing to process after folder-mode filtering.")
        emit_summary_json(args.summary_json, ok=0, overwritten=0, skipped=0,
                          errors=0, log_file=log_file, dry_run=args.dry_run)
        sys.exit(int(_common._links_wait(_G) and not args.dry_run))

    # Up-to-date outputs first, from two stats each: convert_one SKIPs such an
    # item before it looks at its action, so the encode record and the jbrd
    # box below would be read only to be thrown away — on a sync where almost
    # everything is up to date that was nearly the whole planning time.
    _t_plan = time.monotonic()
    n_uptodate, n_derived_unrecorded, n_derived_better = _mark_up_to_date_items(items)
    if n_uptodate:
        logger.info(f"{n_uptodate} file(s) already up to date at the destination: "
                    f"skipped without reading them")
    _to_plan = [it for it in items if it.get("action") != "skip_uptodate"]

    # Classification reads the encoder's d=/e= record (batched) and the jbrd box.
    # Planning opens every file at least twice before the first [n/total] line:
    # on a hard disk that is ~0.15-0.25 s per file, and a 3327-file folder sat
    # almost 8 minutes with nothing on screen after "JXLs found". Announce the
    # phase, and time each part so the log shows where a slow plan went.
    _t_uptodate = time.monotonic() - _t_plan
    if _to_plan:
        logger.info(f"Planning {len(_to_plan)} file(s): reading each one's encode record "
                    f"and checking for a jbrd box — on a hard disk this can take "
                    f"several minutes...")
    _t_rec0 = time.monotonic()
    param_info = _read_encode_params_batch([it["src"] for it in _to_plan])
    _t_records = time.monotonic() - _t_rec0
    _t_jbrd = 0.0
    for it in _to_plan:
        info = param_info[str(it["src"])]
        it["desc"] = info["desc"]
        it["software"] = info["software"]
        it["history"] = info.get("history", "")
        it["comment"] = info.get("comment", "")
        it["src_d"] = info["params"][0] if info["params"] else None
        it["gen"] = info["gen"]
        it["pixels"] = info.get("pixels", 0)
        it["dims"] = (info.get("width", 0), info.get("height", 0))
        it["origin"] = info.get("origin")
        it["scan"] = info.get("scan")
        it["category"], it["reason"] = _classify(info["params"],
                                                 CJXL_DISTANCE, CJXL_EFFORT,
                                                 gen=it["gen"], floor=_floor)
        _category0 = it["category"]
        _t0 = time.monotonic()
        # None: the box could not be read (A-013) — "cannot tell", set
        # aside as skip_unread below, never classified as "not jbrd".
        it["jbrd"] = _jbrd_box_state(it["src"])
        _t_jbrd += time.monotonic() - _t0
        if it["jbrd"] and JBRD_POLICY != "convert":
            it["reason"] = ("jbrd box present: the original JPEG is bit-exact "
                            "recoverable from this file; recompressing would "
                            "destroy that")
        elif it["jbrd"]:
            # --jbrd-policy convert: the user overrode the preservation, but the
            # README promises this is logged PER FILE — once re-encoded, the
            # bit-exact JPEG recovery is gone for good.
            it["reason"] += (" | jbrd box present: recompressing DESTROYS the "
                             "bit-exact JPEG recovery (--jbrd-policy convert)")
            logger.warning(f"jbrd JPEG recovery will be DESTROYED | "
                           f"{it['src'].name} | --jbrd-policy convert")
        it["action"] = _policy_action(it["category"], it["jbrd"])
        # Regeneration guard: the file already carries a lossy generation and
        # this request adds another. d_new > d_old compares one step at a time
        # and cannot see the accumulated loss (~0.2-0.6 dB per generation on
        # top of the byte savings, measured at a fixed file size)
        # — the gen= count can. Independent of --on-downgrade: when both fire,
        # the more conservative action wins.
        it["unrecorded"] = info.get("unrecorded", 0)
        regen = _regeneration_action(it["gen"], CJXL_DISTANCE, it["origin"],
                                     it["unrecorded"])
        if regen is not None:
            _hidden = _hidden_generations(it["origin"], it["unrecorded"])
            _before = ""
            if _hidden and it["unrecorded"]:
                _before = (f" (+{_hidden} the record does not name: a lossy JXL "
                           f"of the transcoder written without its encode "
                           f"record, origin '{it['origin']}')")
            elif _hidden:
                _before = (f" (+{_hidden} before this toolkit: the first master "
                           f"came from '{it['origin']}')")
            it["reason"] += (f" | already at generation {it['gen']}{_before}: "
                             f"another lossy re-encode adds ~0.2-0.6 dB of loss "
                             f"on top of the byte savings (--on-regeneration)")
            combined = _more_conservative(it["action"], regen)
            if combined == "ask" and regen == "ask":
                it["category"] = "regeneration"   # prompt group of its own
            it["action"] = combined
        # Scan guard: a film scan is never re-encoded lossy unless asked
        # (--on-scan). Independent of the others: the more conservative wins.
        scan_act = _scan_action(it["scan"], CJXL_DISTANCE)
        if scan_act is not None:
            it["reason"] += (f" | film scan ({it['scan']}): a lossy re-encode "
                             f"loses what only a new scan could bring back "
                             f"(--on-scan)")
            combined = _more_conservative(it["action"], scan_act)
            if combined == "ask" and scan_act == "ask":
                it["category"] = "film scan"
            it["action"] = combined
        # Round 125 (the owner's note of 2026-12-14): the options that would
        # let this file through, for the advice at the end of a derivative
        # run -- a JPEG archive (jbrd) needs --jbrd-policy convert, which
        # that advice never named.
        it["policy_flags"] = _policy_flags_for(it["jbrd"], _category0, regen, scan_act)
        # A derivative of a split TIFF's THUMBNAIL page (the reduced preview it
        # carried, flagged or a camera's unflagged 160 px one:
        # _is_camera_thumbnail_page) is no delivery copy of the photo: none is
        # made. Not a policy skip — no flag would make one worth writing.
        it["thumb"] = info.get("thumb", False)
        if DERIVATIVE and it["thumb"]:
            it["action"] = "skip_thumbnail"
            it["reason"] = "thumbnail page of a split TIFF: no derivative is made of it"
        # Nor of a scan's IR MASK page (SubfileType 4: SilverFast's infrared
        # page): a 2048 px grey copy of the infrared landed in sRGB_JXL beside
        # the photo (rc7, the targeted review's F4).
        elif DERIVATIVE and info.get("mask", False):
            it["action"] = "skip_thumbnail"
            it["reason"] = "IR mask page of a split scan: no derivative is made of it"
        # Its record could not be read (the batch failed, stalled, or gave no
        # entry): every guard above read it as "no record". Nothing is
        # written from it and the file counts as an error (#690).
        if info.get("unread"):
            it["action"] = "skip_unread"
            it["reason"] = ("its encode record could not be read (exiftool failed or "
                            "stalled on it, or could not parse its XMP): left as it is — run again when the disk "
                            "is less busy")
        # Its jbrd box could not be read (A-013): every policy above read it
        # as "not a JPEG archive", and an archive was re-encoded lossy in
        # place. Same answer as the record's: left as it is, an error.
        if it["jbrd"] is None:
            it["action"] = "skip_unread"
            it["reason"] = ("the jbrd box could not be read (locked by another program, "
                            "or gone?): whether it is a lossless JPEG archive cannot be "
                            "told — left as it is; run again")

    asks = [it for it in items if it["action"] == "ask"]
    if args.dry_run:
        # Round 126 fix pass 2 (m1 of its check): with no one to ask, the
        # real run skips every "ask" (_ask_batch_resolution); its dry run
        # says the same, so its list holds the same policy skips.
        _tty = sys.stdin.isatty() and sys.stdout.isatty()
        for it in asks:
            it["action"] = "ask (dry run: would prompt)" if _tty else "skip"
    else:
        _ask_batch_resolution(asks)

    # In a derivative run a verbatim copy would NOT be the requested recipe:
    # the policy answer "copy" (from --on-downgrade/--on-regeneration/
    # --jbrd-policy, or an interactive answer) becomes a skip. Keep-smaller is
    # off too (main() above), same reason.
    if DERIVATIVE:
        for it in items:
            if it["action"] == "copy":
                it["action"] = "skip"
                it["reason"] += (f" | {_der_what}: a verbatim copy would not be "
                                 f"the requested derivative")

    # Duplicates abort: two WRITING actions onto one destination is never allowed.
    # An up-to-date item counts as one: before it skipped planning it was a
    # convert/copy like the others, and two sources sharing a destination are
    # a collision whether or not this run happens to write it.
    _planned_outputs.clear()        # run-scoped (#615)
    _promoted_identity.clear()      # run-scoped (#618)
    _note_handled((it["src"], it["final"]) for it in items)    # round 126
    _abort_on_output_over_a_source(items, _own_unproven)
    _abort_on_duplicate_outputs(
        [(it["src"], it["final"]) for it in items
         if _action_writes(it["action"])])
    if not args.dry_run:
        _sweep_orphan_temps(it["final"] for it in items
                            if _action_writes(it["action"]))
        _sweep_swap_leftovers(it["final"] for it in items if it.get("in_place"))
        _record_planned_outputs((it["src"], it["final"]) for it in items
                                if _action_writes(it["action"])
                                and not it.get("in_place"))

    # Timed from here, not from _t_plan: the batch prompt above waits on a
    # person, and that wait is not planning.
    _t_out0 = time.monotonic()

    # Cross-run provenance: in a collapsing mode with deletion armed, an
    # existing output must record the SAME origin as the source replacing it —
    # otherwise it is another photo's archive and the run must not overwrite it
    # and delete this source. Both sides carry the ORIGINAL source's markers
    # (the recompressor copies them verbatim), so equality is the proof.
    # Refused items leave the run, but the delete gate still has to see them:
    # a refused page vetoes the deletion of its multi-page siblings.
    provenance_refused = []
    refused_ids = set()

    # A derivative run never overwrites a file that is not one of its own
    # derivatives — even with --overwrite. Pointing --export-jxl-folder at the
    # master folder would otherwise destroy the masters in place.
    derived_refused = []
    if DERIVATIVE:
        existing = [it for it in items
                    if it["action"] in ("convert",)
                    and _path_state(it["final"]) != _PATH_ABSENT]
        # The up-to-date ones skipped above were judged on the same rules.
        _n_unrecorded = n_derived_unrecorded
        _n_better = n_derived_better
        if existing:
            labels = _read_derived_markers_batch([it["final"] for it in existing])
            for it in existing:
                lab = labels.get(str(it["final"]), False)
                if lab is False or lab is None:
                    reason = (f"an existing file at the destination is not a derivative "
                              f"of this run (wanted jxlphoto-derived:{_DERIVED_LABEL}, or "
                              f"its markers cannot be read) — refusing to overwrite what "
                              f"may be an archive")
                    failures.append((str(it["src"]), reason))
                    derived_refused.append(it)
                    if args.dry_run:
                        logger.info(f" DRY | would REFUSE | {it['src'].name} | {reason}")
                    else:
                        logger.error(f"REFUSED | {it['src'].name} | {reason}")
                        _log_rejected_file(str(it["src"]), f"derivative: {reason}")
                else:
                    _why = _rederive_reason(lab, _DERIVED_LABEL,
                                            REDERIVE_ON_ENCODE_CHANGE,
                                            REDERIVE_ON_LOWER_EFFORT)
                    if _why:
                        _FORCE_REDERIVE.add(os.path.normcase(str(it["final"])))
                        logger.info(f" {_why}: re-deriving | {it['src'].name}")
                    else:
                        _note = _derived_keep_note(lab)
                        _n_better += _note == "better"
                        _n_unrecorded += _note == "unrecorded"
            if derived_refused:
                _ids = {id(it) for it in derived_refused}
                items = [it for it in items if id(it) not in _ids]
        if _n_unrecorded:
            logger.info(f"{_n_unrecorded} existing derivative(s) predate the "
                        f"distance/effort record and keep their old encode "
                        f"settings — run once with --overwrite to refresh them")
        if _n_better:
            logger.info(f"{_n_better} existing derivative(s) kept: already encoded "
                        f"at a higher effort than this run's at the same distance "
                        f"(--rederive-on-lower-effort re-derives them)")
    items, other_photos = _refuse_another_photo(
        items, args.workers, strict=DELETE_SOURCE and _run_collapses_structure(
            args.mode, args.output, args.input))
    # Also runs in a dry run — as a PREVIEW: the refusals are reported (and
    # counted in the summary's errors) but no item leaves the plan. Gating this
    # on `not args.dry_run` made the simulation promise outputs the real run
    # would refuse (the decoder and the encoder already preview theirs).
    if (DELETE_SOURCE
            and _run_collapses_structure(args.mode, args.output, args.input)):
        existing = [it for it in items
                    if _action_runs(it["action"]) and not it["in_place"]
                    and _path_state(it["final"]) != _PATH_ABSENT]
        if existing:
            marker_info = _read_source_markers_batch(
                [it["final"] for it in existing] + [it["src"] for it in existing])
            refused = []
            for it in existing:
                out_info = marker_info[str(it["final"])]
                src_info = marker_info[str(it["src"])]
                less = (None if DERIVATIVE or _would_skip(it["src"], it["final"])
                        else _holds_less_why(out_info, src_info))
                if less is None and _markers_match(out_info, src_info, PROVENANCE_CHECK):
                    continue
                refused.append(it)
                if less:
                    reason = _smaller_copy_reason(less)
                elif out_info.get("unread") or src_info.get("unread"):
                    reason = ("the provenance markers could not be read (the exiftool "
                              "batch failed or stalled, or its XMP could not be parsed) — cannot prove the existing "
                              "output is this photo's archive; refusing to overwrite "
                              "it and delete the source (re-run once exiftool reads "
                              "the folder again)")
                else:
                    reason = ("existing output carries no matching provenance marker "
                              "— cannot prove it is this photo's archive; refusing to "
                              "overwrite it and delete the source")
                failures.append((str(it["src"]), reason))
                if args.dry_run:
                    logger.info(f" DRY | would REFUSE | {it['src'].name} | {reason}")
                else:
                    logger.error(f"REFUSED | {it['src'].name} | {reason}")
                    _log_rejected_file(str(it["src"]), f"provenance: {reason}")
            if refused:
                refused_ids = {id(it) for it in refused}
                if not args.dry_run:
                    items = [it for it in items if id(it) not in refused_ids]
                    provenance_refused = refused
                    logger.error(f"  Details: {GUARD_DOC_URL}")
    else:
        # Every other run: an output about to be OVERWRITTEN whose markers
        # name a DIFFERENT origin is refused (see _foreign_overwrite_refusals).
        # Same bookkeeping as above, so a refused page still vetoes the
        # deletion of its multi-page siblings.
        _foreign = _foreign_overwrite_refusals(items)
        if _foreign:
            refused = []
            for it, reason in _foreign:
                refused.append(it)
                failures.append((str(it["src"]), reason))
                if args.dry_run:
                    logger.info(f" DRY | would REFUSE | {it['src'].name} | {reason}")
                else:
                    logger.error(f"REFUSED | {it['src'].name} | {reason}")
                    _log_rejected_file(str(it["src"]), f"provenance: {reason}")
            refused_ids = {id(it) for it in refused}
            if not args.dry_run:
                items = [it for it in items if id(it) not in refused_ids]
                provenance_refused = refused
                for _l in _guard_refusal_hint(False, [_r for _, _r in _foreign]):
                    logger.error(_l)

    # In-place multi-page documents are replaced all-or-nothing: a page that
    # cannot take part must hold the whole group (process_group also vetoes a
    # page that fails at CONVERSION time). Runs in a dry run too, so the preview
    # matches the real run.
    _hold_incomplete_in_place_groups(items)

    _t_outputs = time.monotonic() - _t_out0
    logger.info(f"Planned in {_fmt_secs(_t_uptodate + _t_records + _t_jbrd + _t_outputs)} "
                f"(up-to-date check {_fmt_secs(_t_uptodate)}, "
                f"encode records {_fmt_secs(_t_records)}, jbrd check "
                f"{_fmt_secs(_t_jbrd)}, output checks {_fmt_secs(_t_outputs)})")

    # --- Dry run: report and stop ------------------------------------------
    if args.dry_run:
        # A refused item stays in `items` (its DRY | would REFUSE line was
        # already printed), but it must not inflate the plan or the would-delete
        # count: the real run removes it and deletes nothing for it.
        _plan = [it for it in items if id(it) not in refused_ids]

        # A skipped CONVERT admitted by --delete-skipped is deleted only when
        # its pre-existing output carries this source's markers (the real gate
        # now requires it in every mode); the preview must not promise a
        # deletion the run will KEEP. A skipped COPY is proven by the MD5.
        _dry_prov_ok = {}
        if DELETE_SOURCE and DELETE_SKIPPED:
            _sk = [it for it in _plan if _plan_item_would_skip(it)
                   and it["action"] == "convert"
                   and _path_state(it["final"]) != _PATH_ABSENT]
            if _sk:
                _pm = _read_source_markers_batch(
                    [it["final"] for it in _sk] + [it["src"] for it in _sk])
                for it in _sk:
                    _dry_prov_ok[id(it)] = _markers_prove_archive(
                        _pm.get(str(it["final"])) or {"src": None, "srcsum": None},
                        _pm.get(str(it["src"])) or {"src": None, "srcsum": None},
                        PROVENANCE_CHECK)

        def _dry_deletable(it):
            # Mirrors the real _delete_gate for one item (multi-page veto is
            # not previewed here, as before).
            if it["in_place"] or not _action_runs(it["action"]):
                return False
            ws = _would_skip(it["src"], it["final"])
            if not DELETE_SKIPPED and ws:
                return False
            if DELETE_SKIPPED and ws and it["action"] == "convert":
                return _dry_prov_ok.get(id(it), False)
            return True

        n_convert = sum(1 for it in _plan if it["action"] == "convert"
                        and not _plan_item_would_skip(it))
        n_copy = sum(1 for it in _plan if it["action"] == "copy"
                     and not _plan_item_would_skip(it))
        # An unread encode record is an ERROR of the real run (#690): the
        # preview counts it as one, not as a skip (review N3).
        n_unread = sum(1 for it in _plan if it["action"] == "skip_unread")
        n_skip = len(_plan) - n_convert - n_copy - n_unread
        for it in _plan:
            if _plan_item_would_skip(it):
                logger.info(f" DRY | SKIP (exists) | {it['src'].name}")
                continue
            tag = {"convert": "RECOMPRESS", "copy": "COPY",
                   "skip_unread": "ERROR"}.get(it["action"], "SKIP")
            # Round 126 fix pass (B1): the dry run lists what the real run
            # would list before writing: a policy skip (not in place), an
            # item whose marks could not be read.
            if (it["action"] in ("skip", "ask (dry run: would prompt)")
                    and os.path.normcase(str(it.get("final")))
                    != os.path.normcase(str(it["src"]))):
                _note_not_perfect(it["src"], NP_POLICY, it["reason"]
                                  + (" (the run would ask)" if it["action"] != "skip" else ""),
                                  output=it.get("final"), action="no output (policy)")
            elif it["action"] == "skip_unread":
                _note_not_perfect(it["src"], _common._failure_class(it["reason"]),
                                  it["reason"], output=it.get("final"),
                                  action="not converted (error)")
            if DERIVATIVE and it["action"] == "convert":
                tag = f"DERIVE ({_DERIVED_LABEL})"
            extra = f" ({it['reason']})" if it["action"] != "convert" else ""
            place = " (in place)" if it["in_place"] else ""
            logger.info(f" DRY | {tag} | {it['src'].name} -> {it['final']}{place}{extra}")
        if DELETE_SOURCE or DELETE_SKIPPED:
            # Mirror the real delete gate: an item whose output already exists
            # and would SKIP inside convert_one is deleted only when
            # --delete-skipped widens the gate, and a skipped CONVERT needs the
            # provenance proof. Counting those made the preview promise
            # deletions the run would not perform.
            n_del = sum(1 for it in _plan if _dry_deletable(it))
            whose = "--delete-source" if DELETE_SOURCE else "--delete-skipped"
            logger.info(f" DRY | {whose} would delete {n_del} source(s) "
                        f"after verification; in-place items replace themselves")
        # As the real run counts them: an in-place item is no `overwritten`,
        # its source is the file that goes, and it has a count of its own.
        _written = [it for it in _plan if it["action"] in ("convert", "copy")
                    and not _plan_item_would_skip(it)]
        _replaced = _dry_run_replaced(it["final"] for it in _written if not it["in_place"])
        n_in_place = sum(1 for it in _written if it["in_place"] and it["action"] == "convert")
        if n_in_place:
            logger.info(f"Dry run: {n_in_place} JXL(s) would be REPLACED in place by their "
                        f"recompressed version.")
        _common._only_planned(_OVER_UNASKED, (it["final"] for it in _written))
        _n_unproven = _common._over_unproven(_G, _OVER_UNASKED, dry=True)
        emit_summary_json(args.summary_json, ok=n_convert + n_copy, overwritten=_replaced,
                          skipped=n_skip, errors=len(failures) + n_unread, log_file=log_file,
                          extras={"recompressed": n_convert, "copied": n_copy,
                                  "replaced in place": n_in_place,
                                  _common.SUMMARY_OTHER_PHOTO: len(other_photos),
                                  _common.SUMMARY_UNPROVEN: _n_unproven,
                                  **_common._skip_extras(_SKIPS)},
                          failures=failures, dry_run=True)
        # A simulation exits 0 even with predicted failures (the refusals above):
        # nothing happened, and errors>0 is already in the JSON summary — same
        # contract as the encoder's dry run.
        sys.exit(0)

    # --- Confirmation (destructive runs) ------------------------------------
    any_in_place_convert = any(it["in_place"] and it["action"] == "convert"
                               for it in items)
    destructive = DELETE_SOURCE or any_in_place_convert

    def _plan_touches_sources():
        """Would this plan actually WRITE into a source, or HAND a source to
        the delete gate?

        The old prompt ran BEFORE the plan was known: a no-TTY re-run of an
        already-archived folder (--delete-source, no --delete-skipped) was
        asked for a token it could not answer, exited 3, and would exit 3
        FOREVER — all without a single deletion pending. Now the confirmation
        runs only when the plan contains at least one item that converts in
        place (replacing its source) or converts/copies for real, or one that
        delete-skipped would try to delete. Fail closed: anything uncertain
        counts as a reason to ask."""
        for it in items:
            if not _action_runs(it["action"]):
                continue
            if it["in_place"]:
                return True
            if not _would_skip(it["src"], it["final"]):
                return True
            if DELETE_SKIPPED and _path_state(it["final"]) != _PATH_ABSENT:
                return True
        return False

    if destructive and DELETE_CONFIRM and _plan_touches_sources():
        if any_in_place_convert and not DELETE_SOURCE:
            logger.warning("In-place recompression REPLACES the source JXLs — "
                           "the originals cannot be recovered afterwards")
        if not confirm_deletion_jxl(CJXL_DISTANCE > 0):
            logger.info("Aborted by user at the delete confirmation.")
            emit_summary_json(args.summary_json, ok=0, overwritten=0, skipped=0,
                              errors=0, log_file=log_file)
            sys.exit(3)

    # --- Preflight -----------------------------------------------------------
    # Only what this run will WRITE: a policy skip or an up-to-date output
    # needs no space (a nightly sync counted the whole library).
    if not args.no_preflight:
        _preflight_space([it for it in items
                          if _action_runs(it["action"])
                          and not _plan_item_would_skip(it)])

    # --- Work ----------------------------------------------------------------
    work_items = []
    n_policy_skip = 0
    policy_skipped = []             # round 125: for the advice at the end
    n_thumb_skip = 0
    n_uptodate_skip = 0
    for it in items:
        if it["action"] == "skip_uptodate":
            # Not handed to convert_one: it was never classified, so if its
            # source changed since planning it must wait for the next run
            # rather than be converted past the downgrade/jbrd policies.
            n_uptodate_skip += 1
            logger.info(f" SKIP (exists) | {it['src'].name}")
            continue
        if it["action"] == "skip_thumbnail":
            n_thumb_skip += 1
            logger.debug(f" SKIP (thumbnail page) | {it['src'].name}")
            continue
        if it["action"] == "skip_unread":
            logger.error(f" ERROR | {it['src'].name} | {it['reason']}")
            failures.append((str(it["src"]), it["reason"]))
            continue
        if it["action"] == "skip":
            n_policy_skip += 1
            policy_skipped.append(it)
            logger.info(f" SKIP (policy) | {it['src'].name} | {it['reason']}")
            # Round 126: a destination without its file is on the list; a
            # source that is its own destination (in place) stays as it is.
            if os.path.normcase(str(it.get("final"))) != os.path.normcase(str(it["src"])):
                _note_not_perfect(it["src"], NP_POLICY, it["reason"],
                                  output=it.get("final"), action="no output (policy)")
            continue
        if it["in_place"]:
            # In-place temps wear a .tmp suffix, never a real .jxl name (the
            # v2.1.1 --repair-jbrd pattern): a run killed externally used to
            # leave a complete-looking JXL beside the source (or in staging,
            # when TEMP2_DIR points inside the archive), which the next run
            # picked up as a NEW input and paid another generation for.
            # os.replace does not care about the extension.
            if TEMP2_DIR is not None:
                it["write"] = Path(TEMP2_DIR) / f"{uuid.uuid4().hex}_{it['src'].stem}.tmp"
            else:
                it["write"] = it["src"].parent / f"{uuid.uuid4().hex}_{it['src'].stem}.tmp"
        elif TEMP2_DIR is not None:
            # Same .tmp rule as the in-place temps above: a run killed
            # externally must not leave a complete-looking .jxl lying in the
            # temp dir for the next run to adopt as a NEW input. os.replace
            # does not care about the extension.
            it["write"] = Path(TEMP2_DIR) / f"{uuid.uuid4().hex}_{it['src'].stem}.tmp"
        else:
            # Never write under the final name: a run killed externally
            # (idle-timeout kill, Ctrl+C, power loss) would leave a TRUNCATED
            # file at the final path with a NEW mtime, which the next smart
            # sync then treats as up to date forever. A uuid temp BESIDE the
            # final, promoted with an atomic same-folder os.replace (handled
            # in process_group), means the final name only ever names a
            # verified, complete file. The temp wears a .tmp suffix, never the
            # real .jxl name (the in-place temps above, same rule): an orphan
            # beside the final would otherwise be adoptable as a NEW input on
            # the next run — scanned, paid another generation for, or fed to
            # the delete gate. os.replace does not care about the extension.
            it["write"] = it["final"].parent / f"{uuid.uuid4().hex}_{it['final'].name}.tmp"
        work_items.append(it)

    # The [n/total] progress counter must count what will actually run —
    # after folder-mode filtering and policy skips — not the raw scan count,
    # or the last file shows [38/212] on a 40-file run.
    _counter["total"] = len(work_items)

    # The owner's decision #1: VERIFY_ROUNDTRIP checks what deletes or replaces
    # in place — the tools it needs are asked here, before the first file, for
    # a run that checks without --verify-roundtrip (that flag's own check ran
    # with the others in _configure_run).
    _verify_run = any(it["action"] == "convert" and _verify_wanted(it["in_place"])
                      for it in work_items)
    if _verify_run and not _VERIFY_TYPED:
        _need = []
        if shutil.which("djxl") is None:
            _need.append("djxl on PATH")
        try:
            import numpy  # noqa: F401
            import imagecodecs  # noqa: F401
        except ImportError as e:
            _need.append(f"numpy and imagecodecs ({e})")
        if _need:
            logger.error(f"--verify-roundtrip needs {' and '.join(_need)}: this run "
                         f"deletes or replaces its sources in place, and VERIFY_ROUNDTRIP "
                         f"(on) decodes and compares each re-encode before that — "
                         f"nothing was converted")
            sys.exit(2)

    results, promoted = {}, set()
    gate_errors = []
    interrupted = False
    # The gate's check pool (R3-S2): the run's worker count once the memory
    # cap has spoken; 1 when nothing ran.
    _gate_workers = 1
    # #702: the first Ctrl+C stops the queue (no file starts after it) and lets
    # the files in progress finish; a second one raises. The delete gate runs
    # inside the same handler, as in the other three scripts (rc8, Fable's
    # W1: it ran after the block, and one press during the deletes cut a
    # multi-page group) — never a second entry, which would forget a press.
    try:
        with _ctrl_c_finishes_the_run():
            try:
                if work_items:
                    workers = args.workers
                    _slots = None
                    _to_encode = [it for it in work_items if it["action"] == "convert"]
                    if _to_encode:
                        _VERIFY_IN_RUN = _verify_run      # the effective rule (#1)
                        try:
                            workers, _slots = _memory_capped_pipeline(
                                args.workers, max(it.get("pixels", 0) for it in _to_encode),
                                CJXL_DISTANCE, CJXL_EFFORT, CJXL_BUFFERING,
                                cjxl_pixels=_largest_encode_pixels(_to_encode))
                        finally:
                            _VERIFY_IN_RUN = None
                    _gate_workers = workers
                    # The semaphore only matters when some workers must wait for a slot.
                    _set_cjxl_slots(_slots if _slots is not None and _slots < workers
                                    else None)
                    # V1: each of the cjxl running at once gets its share of the threads.
                    with _cjxl_threads_while(min(
                            _slots if _slots is not None and _slots < workers else workers,
                            max(1, len(_to_encode)))):
                        results, promoted = process_group(work_items, workers)
            except KeyboardInterrupt:
                interrupted = True
                logger.error("Interrupted (Ctrl+C) — finishing the summary with what is done.")
                # Fall through to the summary with partial results; exit 130 below.
            finally:
                _set_cjxl_slots(None)

            # EVERY planned item, not just the ones that ran: policy-skipped and
            # refused pages must still veto the deletion of their multi-page siblings.
            gate_errors = _delete_gate(items + provenance_refused + other_photos, results, promoted,
                                       workers=_gate_workers) or []
    except KeyboardInterrupt:
        interrupted = True
        logger.error("Interrupted (Ctrl+C) in the delete gate — no group was left half "
                     "deleted; the summary follows with what is done.")

    # --- Summary -------------------------------------------------------------
    counts = _count_results(results)
    ok = counts["ok"]
    copied = counts["copied"]
    overwritten = counts["overwrite"]
    skipped = counts["skipped"] + n_policy_skip + n_thumb_skip + n_uptodate_skip
    # "aborted" is not an error: those files were never attempted because the
    # run gave up early (disk full, interrupt). They are reported separately
    # and only real failures count towards the exit code.
    n_aborted = counts["aborted"]
    # The delete gate's refusal of the whole run is an error (decision #3).
    failures.extend(gate_errors)
    errors = counts["error"] + len(failures)
    for src_str, (s, _f) in results.items():
        if s in ("error", "aborted"):
            failures.append((src_str, _error_details.pop(src_str, s)))
    # A status none of the counts knows (a new one, forgotten there) is an
    # error, never silence (refactor plan 261113, A4).
    errors += len(counts["uncounted"])
    failures.extend(counts["uncounted"])

    done_line = (f"\nDone: {ok} recompressed | {copied} copied | {overwritten} overwrites "
                 f"(incl. copies) | {skipped} skipped | {errors} errors")
    if n_aborted:
        done_line += f" ({n_aborted} not attempted — the run had already aborted)"
    logger.info(done_line)
    if other_photos:
        logger.warning(f"Refused, the output's name is another photo's: {len(other_photos)} "
                       f"JXL(s) (each one is listed; so at every run until one of the two is "
                       f"moved or renamed)")
    if _COLOUR_ROUTES["python"] or _COLOUR_ROUTES["magick"]:
        logger.info(f"Colour conversion: {_COLOUR_ROUTES['python']} in Python, "
                    f"{_COLOUR_ROUTES['magick']} with ImageMagick")
    # In a derivative run a policy skip means NO derivative at all, not "up to
    # date"; folded into "skipped" above it read like a finished folder.
    if DERIVATIVE and n_policy_skip:
        # Round 125: the option that writes each one, by its reason (a JPEG
        # archive needs --jbrd-policy convert, which the old line never named).
        logger.warning("\n".join(
            [f"{n_policy_skip} file(s) got NO derivative (SKIP (policy) above):"]
            + _no_derivative_advice(policy_skipped)))
    if n_thumb_skip:
        logger.info(f"{n_thumb_skip} thumbnail or IR mask page(s) of split TIFFs skipped: "
                    f"a derivative is made of the photo, not of the preview or the "
                    f"infrared its TIFF carried.")

    _n_mem = sum(1 for _src, _detail in failures
                 if any(s in str(_detail).lower() for s in _MEMORY_ERROR_SIGNATURES)
                 and not any(w in str(_detail).lower()
                             for w in _NOT_MEMORY_WORDS))
    if _n_mem:
        logger.warning(f"{_n_mem} error(s) look like the system ran out of "
                       f"memory — lower --workers or WORKER_MEMORY_FRACTION, "
                       f"or use --buffering 1. Sync mode retries them on the "
                       f"next run.")
    if _aborted():
        logger.error(f"Run aborted early: {_aborted()}")
    if DELETE_SOURCE or DELETE_SKIPPED:
        logger.info(f"Delete stats: {_delete_stats['deleted']} deleted, "
                    f"{_delete_stats['deleted_archived']} already-archived deleted, "
                    f"{_delete_stats['kept']} kept")

    # The wrapper's manifest recap pops the deletion labels by name: one
    # spelling, in jxl_photo_common.py ("deleted sources" was invisible there).
    # The wrapper's table reads "ovw" as PART of "OK" (the other three scripts
    # count an overwrite in both, since v1.8.3): ok holds every file written,
    # re-encoded or copied, new or over an existing output; overwritten the
    # ones that replaced an existing output, by a re-encode or by a copy.
    # Sent as separate buckets, a --overwrite run read "OK 0 | ovw 8438".
    reencoded = ok + overwritten
    copied_over = sum(1 for _src, (_s, _f) in results.items()
                      if _s == "copied" and _src in _COPIED_OVER_EXISTING)
    extras = {"recompressed": reencoded, "copied (policy/not smaller)": copied,
              _common.SUMMARY_DELETED: _delete_stats["deleted"],
              _common.SUMMARY_DELETED_ARCHIVED: _delete_stats["deleted_archived"],
              _common.SUMMARY_KEPT: _delete_stats["kept"],
              _common.SUMMARY_REFUSED: len(provenance_refused),
              _common.SUMMARY_OTHER_PHOTO: len(other_photos),
              _common.SUMMARY_UNPROVEN: _common._over_unproven(_G, _OVER_UNASKED),
              **_common._skip_extras(_SKIPS)}
    emit_summary_json(args.summary_json, ok=reencoded + copied,
                      overwritten=overwritten + copied_over,
                      skipped=skipped, errors=errors, log_file=log_file,
                      extras=extras, failures=failures)
    _report_staging_leftovers(TEMP2_DIR)

    if interrupted or _interrupted():
        sys.exit(130)
    if _aborted():
        sys.exit(2)
    sys.exit(1 if errors > 0 or other_photos or _common._links_wait(_G) else 0)


if __name__ == "__main__":
    _common._ctrl_c_stops_children(_G)      # C4
    try:
        main()
    except KeyboardInterrupt:       # #702
        sys.exit(_common._interrupted_exit(_G))     # 130; a line if planning (A-150)

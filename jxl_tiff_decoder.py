#!/usr/bin/env python3
"""
jxl_tiff_decoder.py — Batch JPEG XL → TIFF 16-bit converter with ICC preservation

Features:
- JPEG preview includes ICC profile (correct colors in Windows Explorer)
- TIFF structure: 16-bit as page 0 (primary), JPEG preview as page 1 (thumbnail flag)
- Windows Explorer shows color-managed thumbnails
- File integrity verification before source deletion (v1.3+)

Usage:
 py jxl_tiff_decoder.py input/ [--mode 0-8] [--workers N] [--overwrite] [--sync]
 py jxl_tiff_decoder.py photo.jxl --mode 1

Requirements:
 pip install tifffile numpy Pillow
 djxl (libjxl) → https://github.com/libjxl/libjxl/releases
 exiftool → https://exiftool.org
"""

import subprocess, os, tempfile, threading, logging, sys, shutil, re, struct, uuid, io, json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import time
import contextlib
import argparse
import numpy as np
from PIL import Image
# PIL_MAX_IMAGE_PIXELS (user setting, below) is applied to Image.MAX_IMAGE_PIXELS
# right after its definition — not here.
try:
    from PIL import ImageCms
except ImportError:
    ImageCms = None
import tifffile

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

logger = logging.getLogger(__name__)

# ExifTool detection - try multiple name variants
_exiftool_cmd = None
def _get_exiftool_cmd(*a, **k): return _common._get_exiftool_cmd(_G, *a, **k)


_is_relative_to = _common._is_relative_to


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


# The existing TIFF each conversion judged safe to replace (this decoder's
# own, unedited output — or --overwrite), as os.stat saw it at that moment;
# None when there was none. Keyed by normcased final path, reset per run.
_judged_outputs = {}


def _output_changed_since_judged(final_path) -> bool:
    """Has the destination changed since its conversion judged it (#560)?

    The judgement (ours, not edited) comes when a group's decode STARTS; the
    swap comes when it ends — or, with staging, when the whole folder is
    done. A decoded TIFF is a file people edit: one saved in Photoshop in
    between was replaced by the fresh decode, the edit gone. A destination
    that appeared since an "absent" verdict counts as changed too."""
    key = os.path.normcase(str(final_path))
    if key not in _judged_outputs:
        return False
    st = _judged_outputs[key]
    if st is None:
        # Round 122 (U-31): a destination that cannot be looked at now is not
        # "still absent" (os.path.exists said False on any error: fail open).
        return _path_state(final_path) != _PATH_ABSENT
    try:
        now = os.stat(final_path)
    except OSError:
        return True
    return (now.st_size, now.st_mtime_ns) != (st.st_size, st.st_mtime_ns)


_CHANGED_WHILE_DECODING = ("the existing TIFF changed while it was being decoded over "
                           "(an edit saved meanwhile?) — it was left as it is and the "
                           "fresh decode discarded; the source is kept")


def _judged_change_reason(final_path):
    """Why the TIFF must not land now, or None: its folder lies behind a link (modes 6 and 7,
    _common._landing_problem), or _output_changed_since_judged. The checker
    _promote_from_staging takes (A-018)."""
    return _common._landing_problem(_G, final_path) or (
        _CHANGED_WHILE_DECODING if _output_changed_since_judged(final_path) else None)


# (size, mtime_ns) of each TIFF right after THIS run put it at its final name
# (the local os.replace or the move out of staging), keyed by normcased final
# path; False = it could not be read then. The delete gate runs after the WHOLE
# pool: a TIFF saved over in between (a crop, another run's output) certified
# the deletion of the JXLs it is not a copy of (A-015). Cleared per run.
_written_outputs = {}


# Round 113 (U-05): normcased FINAL path -> the jxlphoto-pixsum of the pages
# this run's worker wrote there and read back whole. The delete gate proves a
# fresh output ("ok"/"overwrite") against THIS record — never another path's
# (staging and final names differ), and a path without one keeps its JXLs.
# Cleared per run, with _written_outputs.
_written_pixsums = {}
_written_pixsums_lock = threading.Lock()


def _note_written_pixsum(final_path, pixsum) -> None:
    with _written_pixsums_lock:
        _written_pixsums[os.path.normcase(str(final_path))] = pixsum


def _written_pixsum(final_path):
    with _written_pixsums_lock:
        return _written_pixsums.get(os.path.normcase(str(final_path)))


def _note_written(final_path) -> None:
    key = os.path.normcase(str(final_path))
    try:
        st = os.stat(final_path)
    except OSError:
        _written_outputs[key] = False
    else:
        _written_outputs[key] = (st.st_size, st.st_mtime_ns)


def _changed_since_written(final_path):
    """Why the TIFF at `final_path` is no longer the one this run wrote, or
    None. A path this run never recorded (a direct caller, a test) is not
    checked."""
    rec = _written_outputs.get(os.path.normcase(str(final_path)))
    if rec is None:
        return None
    if rec is False:
        return "the TIFF could not be read right after this run wrote it"
    try:
        st = os.stat(final_path)
    except OSError as e:
        return f"the TIFF could not be checked ({e})"
    if (st.st_size, st.st_mtime_ns) != rec:
        return ("the TIFF changed after this run wrote it (saved over, or another "
                "run replaced it?)")
    return None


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


_marker_matches = _common._marker_matches



_marker_anchor_index = _common._marker_anchor_index

_argfile_safe = _common._argfile_safe


_collapse_list_reset = _common._collapse_list_reset


_struct_escape = _common._struct_escape


_history_mime = _common._history_mime


def _history_args(*a, **k): return _common._history_args(_G, *a, **k)


def _guard_refusal_hint(*a, **k): return _common._guard_refusal_hint(_G, *a, **k)


# Charset directives for exiftool argfiles:
# - FileName=UTF8: file paths in the argfile are UTF-8 (Windows default is the
#   system codepage, so non-ASCII paths would not be found).
# - UTF8: tag VALUES read/written are UTF-8, so non-ASCII metadata (captions,
#   CreatorTool, Relation items) round-trips without codepage corruption.
_ARGFILE_CHARSET = "-charset\nFileName=UTF8\n-charset\nUTF8\n"
# Does this exiftool run several commands in one process with a status
# each? {exiftool command: bool}, asked once (_exiftool_batch_ok).
_EXIFTOOL_BATCH = {}
# The kept-open ExifTool processes of this script (EXIFTOOL_STAY_OPEN).
_EXIFTOOL_POOL = _common._ExiftoolPool()
# --serve (_common._serve): the log every job of a serve process writes to;
# what one run keeps about the files it saw, emptied before each job (a file
# rewritten between two jobs with the same size and date is read again); the
# facts about the tools a serve process keeps on purpose; this script's
# options a serve process refuses (none beyond the common ones).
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
# What it skips although the TIFF there does not say that it was decoded from that JXL:
# the counts (_common._settle_skips). Run state.
_SKIPS = {}
_NOT_PERFECT_WHAT = "TIFF"
_METADATA_UNEXPECTED_FILES = set()
_SERVE_LOG = None
# Round 129 (#1120): what a group's decode said it leaves out of the TIFF
# ({normcase main JXL: {(the TIFF's page, group, key)}}, _note_exif_left_out),
# for the metadata check's "if_not_carried": the same loss on a page the
# decoder did not name stays unexpected. Run state, cleared per run.
_unarchived_content_keys = {}
_SERVE_FILE_CACHES = ("_SKIPS", "_NOT_PERFECT", "_NOT_PERFECT_HANDLED", "_NOT_PERFECT_LAST",   # round 126
                      "_unarchived_content_keys",             # round 129: per run
                      "_content_id_cache", "_JXLINFO_CACHE",
                      "_JXLINFO_NOTES",     # its notes once per JOB, as a call (#711)
                      "_written_outputs",   # A-015: per run
                      "_written_pixsums",   # round 113: per run
                      "_EDITED_REPLACED",   # A-059: per run
                      "_page_ifd_tags", "_page_ifd_unread",   # A-023: per run
                      "_dropped_pages_by_jxl",                # A-026: per run
                      "_exif_inherited_jxls",                 # round 119: per run
                      "_UNOPENABLE_NAMES_SAID",               # A-098: per run
                      "_codesum_tokens_by_jxl", "_CODESUM_NONE",   # round 115
                      "_tagbox_tokens_by_jxl", "_tagbox_file_page",  # round 123
                      "_METADATA_LEFT_OUT", "_METADATA_LEFT_OUT_FILES",
                      "_METADATA_UNEXPECTED_FILES")          # round 124: per run
# The decoded TIFFs an --overwrite run replaced although they had been edited
# since this decoder wrote them (A-059): their paths, said again at the end of
# the run (_log_edited_replaced). Run state, cleared per run.
_EDITED_REPLACED = []
# The names ending in a space or a dot this run's walk already WARNED about
# (A-098, _warn_unopenable_names): each said once. Cleared per run.
_UNOPENABLE_NAMES_SAID = set()
_SERVE_TOOL_FACTS = ("_EXIFTOOL_BATCH",)
_SERVE_REFUSED = ()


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
_TEMP_PNG_ARGS = ["-define", "png:compression-level=0"]


def _run_captured(*a, **k): return _common._run_captured(_G, *a, **k)


def _run_to_memory(*a, **k): return _common._run_to_memory(_G, *a, **k)
def _decode_jxl_for_verify(*a, **k): return _common._decode_jxl_for_verify(_G, *a, **k)


_stderr_tail = _common._stderr_tail
_without_paths = _common._without_paths


def _exiftool_source(*a, **k): return _common._exiftool_source(_G, *a, **k)


_EXIF_UNSAFE_TIFF_TAGS = _common._EXIF_UNSAFE_TIFF_TAGS
_matrix_shaper_profile = _common._matrix_shaper_profile
_lcms_curve_forward = _common._lcms_curve_forward


def _xmp_block_args(*a, **k): return _common._xmp_block_args(_G, *a, **k)


def _run_exiftool_argfile(*a, **k): return _common._run_exiftool_argfile(_G, *a, **k)


def _exiftool_batch(*a, **k): return _common._exiftool_batch(_G, *a, **k)


_RELATION_BATCH_HEAD = _common._RELATION_BATCH_HEAD


def _exiftool_commands(*a, **k): return _common._exiftool_commands(_G, *a, **k)


def _check_external_tools(dry_run: bool = False) -> None:
    """Fail fast when a required external program is missing.

    Without this the batch dies file by file with a cryptic FileNotFoundError —
    or, worse, succeeds in a degraded way: with no exiftool the multi-page
    markers cannot be read at all, every page decodes as a STANDALONE single
    page TIFF, and `--mode 8 --delete-source` then removes the JXLs that held
    those markers. The pixels survive, the multi-page structure does not.
    """
    missing = [name for name in ("djxl", "exiftool")
               if shutil.which(_get_exiftool_cmd() if name == "exiftool" else name) is None]
    if not missing:
        return
    if dry_run:
        logger.warning(f"Missing external tool(s): {', '.join(missing)} "
                       f"(dry run continues, but a real run would fail)")
        return
    for name in missing:
        if name == "djxl":
            logger.error("djxl not found in PATH. Install libjxl and add djxl to PATH. "
                         f"Or choose a copy: {_common._setup_command()}")
        else:
            logger.error("exiftool not found in PATH. It is REQUIRED: without it the "
                         "multi-page markers cannot be read and every page would decode "
                         "as a separate single-page TIFF. https://exiftool.org "
                         f"Or choose a copy: {_common._setup_command()}")
    sys.exit(1)


_tool_version = _common._tool_version


def _warn_if_temp_path_long(*a, **k): return _common._warn_if_temp_path_long(_G, *a, **k)


def _warn_if_libjxl_too_old(exe: str = "djxl") -> None:
    """libjxl < 0.11 is not supported (see README). Say so once, up front:
    the failures it produces otherwise are cryptic and affect every file.

    Through _tool_version, like the encoder: its per-run cache is where each
    output's History entry reads the libjxl version, so the workers never
    probe djxl themselves (#668: a probe that timed out there left the whole
    run's History without it)."""
    ver = _tool_version(exe)
    if ver is None:
        return
    if ver[:3] < (0, 11, 2):
        logger.warning(
            f"{exe} {'.'.join(map(str, ver))} is older than the supported minimum "
            f"(0.11.2). Conversions may fail in ways that are hard to diagnose — "
            f"upgrade libjxl: https://github.com/libjxl/libjxl/releases")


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


def _provenance_ok(*a, **k): return _common._provenance_ok(_G, *a, **k)


def _provenance_proves_archive(*a, **k): return _common._provenance_proves_archive(_G, *a, **k)


def _provenance_marker_args(*a, **k): return _common._provenance_marker_args(_G, *a, **k)


_TIFF_SIGNATURES = {(b"II", b"\x2a\x00"), (b"II", b"\x2b\x00"),
                    (b"MM", b"\x00\x2a"), (b"MM", b"\x00\x2b")}

# Round 113: the TIFF read by a reader that is not tifffile, and tifffile's
# logger read (common, pure).
_tiff_structure_problem = _common._tiff_structure_problem
_tifffile_strict = _common._tifffile_strict
_page_array_strict = _common._page_array_strict
_DAMAGED_PREFIX = "the TIFF is damaged or cut short"


def _verify_tiff_integrity(tiff_path: Path) -> bool:
    """Verify TIFF file integrity before deleting source JXL.

    Checks:
    1. File exists and size > 0
    2. Valid TIFF signature (II* or MM*)
    3. Can be opened by tifffile
    """
    if not tiff_path.exists():
        return False

    try:
        stat = tiff_path.stat()
        if stat.st_size == 0:
            return False

        # Check TIFF signature (first 4 bytes)
        with open(tiff_path, 'rb') as f:
            header = f.read(4)

        if len(header) < 4:
            return False

        # TIFF signature: II (little-endian) or MM (big-endian) followed by
        # 42 (classic) or 43 (BigTIFF), in THAT byte order (#585: BigTIFF
        # was refused, and II with a big-endian 42 passed).
        if (header[0:2], header[2:4]) not in _TIFF_SIGNATURES:
            return False

        # Round 113 (U-05): the structure proven by a reader that is not
        # tifffile — tifffile pads a strip cut short or of no bytes with
        # zeros, and ends a cut chain of pages early, saying so only on its
        # logger. Every strip inside the file, every Deflate strip inflated.
        if _tiff_structure_problem(tiff_path) is not None:
            return False

        # Then every page decoded, with what tifffile only logs as an error
        # (_read_pages_strict), one page in memory at a time.
        for _page in _read_pages_strict(tiff_path):
            del _page
        return True
    except Exception:
        # OSError/IOError/tifffile.TiffFileError and any parser error on
        # malformed data (struct.error, ValueError) all mean "do not delete
        # the source".
        return False


def _read_pages_strict(tiff_path: Path, pages=None):
    """Yields the pixel arrays of the first `pages` pages of the TIFF (every
    page when None), one at a time (a page is read when the caller asks for
    it: the worker still holds the arrays it wrote, so the whole TIFF is never
    held a second time), each read by _page_array_strict, the walk of the
    chain inside _tifffile_strict. Raises, while it is iterated, on any
    problem — a page missing, or anything tifffile logged.

    Force a REAL read — tifffile is lazy, so a truncated TIFF can pass a
    header-only open while its pixel data is missing, and this stands in front
    of an irreversible delete. EVERY page is decoded, not just the last one:
    damage that lives in an EARLIER page of a multi-page reconstruction used
    to pass — asarray() on the last page alone never touched it. Each read
    decodes a WHOLE page (~187 MB and a full decode for a 93 MP scan page);
    the cost is accepted on purpose."""
    with _tifffile_strict() as said, tifffile.TiffFile(str(tiff_path)) as tif:
        n = len(tif.pages)
        if said:
            raise RuntimeError(f"tifffile: {said[0]}")
        if n == 0:
            raise RuntimeError("the TIFF has no page")
        want = n if pages is None else pages
        if want < 1 or n < want:
            raise RuntimeError(f"the TIFF has {n} page(s), {want} expected")
        for i in range(want):
            yield _page_array_strict(tif, i)


def _written_tiff_problem(tiff_path: Path, pixsum):
    """Why the TIFF this run wrote at `tiff_path` is not the pixels it wrote,
    or None (round 113, U-05). `pixsum` is the jxlphoto-pixsum the worker
    computed from the arrays BEFORE the write ("<pages>:<md5>"); None = no
    record, which proves nothing (the caller keeps its JXLs).

    The structure first (_tiff_structure_problem: every strip inside the
    file, every Deflate strip inflated whole), then the pages read again
    (_read_pages_strict) and their _pixel_sum compared with the record: a
    strip zeroed by a bad sector, a bit flipped in an uncompressed or LZW
    strip, a strip cut short all change it."""
    if pixsum is None:
        return "this run holds no record of the pixels it wrote there"
    if not _verify_tiff_signature(tiff_path):
        return "it is not a TIFF (missing, empty or no TIFF header)"
    try:
        problem = _tiff_structure_problem(tiff_path)
    except MemoryError:
        return "it could not be checked (out of memory)"
    if problem:
        return f"{_DAMAGED_PREFIX} ({problem})"
    try:
        pages = int(str(pixsum).split(":", 1)[0])
        read = _read_pages_strict(tiff_path, pages)
        try:
            now = _pixel_sum(read)
        finally:
            read.close()      # the strict block ends even when the sum fails
    except Exception as e:
        return f"it could not be read back ({e})"
    if now != pixsum:
        return "its pixels read back are not the pixels written"
    return None


def _verify_tiff_signature(tiff_path: Path) -> bool:
    """The file exists, is not empty and starts with a TIFF header."""
    try:
        with open(tiff_path, 'rb') as f:
            header = f.read(4)
    except OSError:
        return False
    return len(header) == 4 and (header[0:2], header[2:4]) in _TIFF_SIGNATURES


# ─────────────────────────────────────────────
# USER SETTINGS - GENERAL
# ─────────────────────────────────────────────

DJXL_OUTPUT_DEPTH = 16
# Output bit depth for TIFF (8 or 16).
# 16 is recommended for maximum quality preservation (especially for further editing).
# 8 can be used for web/delivery to save ~50% space.

TIFF_COMPRESSION = "zip"
# TIFF compression method. Options: "uncompressed", "lzw", "zip"
# "uncompressed" - No compression, largest files, fastest write
# "lzw" - LZW compression, good compatibility, medium size
# "zip" - Deflate/ZIP compression, best compression, recommended (default)

ADD_JPEG_PREVIEW = True
# Add an embedded JPEG preview/thumbnail to the TIFF file.
# True → Add JPEG preview (default, recommended)
# False → No preview, slightly smaller file

JPEG_PREVIEW_SIZE = 256
# Maximum dimension (width or height) of the JPEG preview.
# Default: 256 pixels (similar to Capture One's ~160px).

THUMBNAIL_HANDLING = "include"
# How to handle JXL files with a _thumbnail suffix when reconstructing multi-page TIFFs.
# "ignore"   → Ignore _thumbnail.jxl files; the reconstructed TIFF will contain only
#              real pages.
# "include"  → Include _thumbnail.jxl pages in the reconstructed TIFF (default).
# "generate" → [NOT YET IMPLEMENTED] Generate a thumbnail from page 0 if no
#              _thumbnail.jxl exists. Currently shows a warning/fallback message.

THUMBNAIL_SUFFIX = "_thumbnail"
# Suffix used to identify thumbnail JXLs produced by the encoder.
# Must match the encoder's THUMBNAIL_SUFFIX setting.

RECONSTRUCT_MULTIPAGE = True
# When True, JXLs carrying the encoder's multi-page marker are rejoined into a
# single multi-page TIFF. When False, every JXL decodes to its own TIFF. Only
# marked files are ever merged, so independently-named files are safe either way;
# this flag exists to fully disable reconstruction if desired (--no-reconstruct-multipage).

DEPTH_POLICY = "preserve_original"
# Bit depth policy per page. "preserve_original" keeps each page's original bit
# depth (the default since 2.31.1-dev9, the owner's decision #25: the TIFF that
# comes back is the TIFF that went in). "force16" always outputs 16-bit.
# "preserve_thumbnails" keeps real pages at 16-bit but restores 8-bit thumbnails
# if the original was 8-bit (the default before). Pages without a jxlphoto-depth
# marker fall back to 16-bit.

MULTIPAGE_MARKER_PREFIX = "jxlphoto-mpg:"
# Must match the encoder's MULTIPAGE_XMP_MARKER. Stored in XMP-dc:Relation (a bag/list).

DROPPEDPAGE_PREFIX = _common.DROPPEDPAGE_PREFIX
# A thumbnail page the encoder left out (A-026): rebuilt from the main image,
# never carried into the TIFF's XMP (see jxl_photo_common.py).

ICC_PROFILE_PREFIX = _common.ICC_PROFILE_PREFIX
# Must match the encoder's: "jxlphoto-iccprofile:<base64>" in dc:Relation is
# the ORIGINAL ICC profile, byte for byte. JXLs written up to v2.18.x carry it
# in XMP CreatorTool as "ICC:<base64>" instead; both are read (_carried_icc).

ICC_INHERITED_FLAG = "jxlphoto-icc:inherited"
# Must match the encoder's ICC_INHERITED_XMP_FLAG. Indicates that a page inherited
# its effective ICC from IFD0; the reconstructed TIFF should not write an ICC tag on
# that page, matching the original structure.

SUBFILETYPE_PREFIX = "jxlphoto-subfiletype:"
# Must match the encoder's SUBFILETYPE_XMP_PREFIX. Carries the original SubfileType
# value for non-standard page types (e.g. 4 for transparency/IR masks).

GRAYSCALE_FLAG = "jxlphoto-grayscale"
# Must match the encoder's GRAYSCALE_XMP_FLAG. Indicates the page was encoded as
# single-channel grayscale and should be restored as a 2D TIFF page.

EXTRASAMPLES_PREFIX = "jxlphoto-extrasamples:"
# Must match the encoder's EXTRASAMPLES_XMP_PREFIX: the original TIFF
# ExtraSamples of a page with a 2nd/4th channel (0 = unspecified, e.g. a
# scanner's IR channel; 1 = associated alpha; 2 = unassociated alpha). JXLs
# without it (older encodes, third-party files) keep the old default,
# unassociated alpha.

SCAN_PREFIX = "jxlphoto-scan:"
# Must match the encoder's SCAN_XMP_PREFIX: the JXL came from a film scan
# (raw/final). A fact about the source the encoder re-derives from the TIFF,
# so it is not carried into the TIFF.

TIFFTAG_PREFIX = "jxlphoto-tifftag:"
# Must match the encoder's TIFFTAG_XMP_PREFIX: one private TIFF tag of the
# page that exiftool cannot copy, "<code>:<type>:<hex bytes>" (SilverFast's
# 35243/35244). Written back as a raw tag on the same page.

PIXSUM_PREFIX = "jxlphoto-pixsum:"
# "<pages>:<md5>" of the pixel pages THIS decoder wrote into a TIFF. A TIFF
# that still carries our jxlphoto-src marker but whose pixels no longer match
# was edited after the decode (Photoshop keeps the XMP): the smart sync must
# not overwrite that edit, nor let --delete-skipped delete the JXL on its
# strength (D5 of the 2026-10-08 audit). TIFFs decoded before it existed carry
# none and are treated as before.

REDUCED_PREFIX = "jxlphoto-reduced:"
# "jxlphoto-reduced:<what>" in the dc:Relation of a TIFF this decoder wrote
# that is NOT a full copy of its JXL (A-003, 2.31.1-dev7), one token per
# reason: depth8 (--depth 8 from a deeper source), matrix (--matrix), basic
# (--basic replaced the profile recorded in XMP), a2b (a lossy ICC blob of an
# A2B-only profile: the colours are an approximation), target-icc (converted
# to another profile), exif (round 119: a tag of the page's EXIF block the
# TIFF page could not take -- a maker note whose offsets cannot follow it, a
# 64-bit type), none (--none, round 128: _none_mark_packet, the one mark such
# a TIFF carries). The TIFF keeps its jxlphoto-src/srcsum (it is still
# this decoder's output: the sync is unchanged), but a later --delete-skipped
# never deletes the JXL on its strength, and the encoder never writes it over
# that JXL (#1111). The encoder drops it from a master.
REDUCED_CODES = ("depth8", "matrix", "basic", "a2b", "target-icc", "exif", "none")

DEPTH_FLAG = "jxlphoto-depth:"
# Must match the encoder's DEPTH_XMP_PREFIX. Carries the original BitsPerSample
# value (8 or 16) for the page so the decoder can honor --depth-policy.

PAGE_PREFIX = _common.PAGE_PREFIX

PAGES_PREFIX = "jxlphoto-pages:"
# Must match the encoder's PAGES_XMP_PREFIX. Carries how many JXLs the split
# produced, which is the only way to tell a COMPLETE group from a truncated
# one: pages {0,1} of a three-page scan look exactly like a two-page scan.
# Note it does not collide with PAGE_PREFIX under startswith() — the colon
# ends "jxlphoto-page:" before the "s".
#
# Archives written before this marker existed carry none. "No count" means
# "cannot tell", not "incomplete": refusing every multi-page archive anyone
# already owns is bug #271's dead end, and the contiguity check below still
# catches the missing-page cases that need no count at all.

SRC_PREFIX = "jxlphoto-src:"
SRCSUM_PREFIX = "jxlphoto-srcsum:"
DERIVED_XMP_PREFIX = "jxlphoto-derived:"
# The recipe marker the recompressor/transcoder write on a DERIVATIVE (colour
# conversion, resize, sharpening). Must match theirs. Never copied onward:
# a file decoded from a derivative and encoded again is a NEW master, and a
# master carrying it reads as a derivative to their "only overwrite our own
# derivatives" guard (E8/D4 of the 2026-10-08 audit).
# Must match the encoder's SRC_XMP_PREFIX / SRCSUM_XMP_PREFIX. They record WHICH
# source made a JXL, so a later encode can refuse to overwrite one archive with
# a different photo that happens to share its name. Nothing here uses them —
# they are listed so the reconstructed TIFF is stripped of them like every other
# internal marker.

THUMB_FLAG = "jxlphoto-thumb"
# Must match the encoder's THUMB_XMP_FLAG. Marks thumbnail pages of a split
# without relying on the _thumbnail filename suffix.

TEMP_DIR = None
# Temporary directory for intermediate files.
# None → use system temp
# Ex: → r"E:\\temp_jxl"
# No '%' in its path (nor in the system temp's when None): ExifTool reads it
# as a format code, so a run with one stops before its first file (v2.31.0).

DJXL_TIMEOUT = 900
# Timeout (seconds) for each djxl invocation. 600s can be tight for very large
# JXLs (45-100MP) with many workers competing for CPU/disk; a timeout becomes
# a per-file error (output cleaned up), never a hung batch.

EXIFTOOL_TIMEOUT = DJXL_TIMEOUT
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
# Staging directory for output TIFFs during conversion.
# None → disabled: TIFFs written directly to final destination
# Example: r"E:\\staging_tiff"

VERIFY_STAGING_COPY = True
# A move out of staging to ANOTHER drive is a copy. True -> the copy is read
# back and compared with the staged file (size + MD5) before it takes the final
# name, in every run. False -> only in a run that deletes its sources (there
# the comparison always runs, whatever this says). One drive: a rename, never
# compared (nothing to compare).

OVERWRITE = "smart"
# False → skip existing TIFFs (safe for resuming)
# True → always overwrite
# "smart" → only reconvert if JXL is newer than TIFF

PROVENANCE_CHECK = "path"
# How an EXISTING output is matched to the source about to replace it.
# With DELETE_SOURCE in modes 2/4/5/6/7 (which drop folder structure, so two
# sources in different folders resolve to the same output) EVERY existing
# output must prove it came from these JXLs; without this a second run
# overwrote the first archive and deleted both originals. Every other run
# still refuses to OVERWRITE a TIFF whose marker names DIFFERENT JXLs, and
# the smart sync never treats one as up to date: the overwrite is the loss
# when an earlier run already deleted that other photo's JXL (#268).
# "path"    -> the recorded LOCATION must match. Free. Survives re-decoding
#              in place, not a moved folder.
# "content" -> also accepts matching source BYTES, so it survives moved
#              folders, at the cost of reading each source. A superset of
#              "path" on purpose (see _provenance_ok).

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
# Only in a run that deletes its sources, or where an original was set aside
# ("jxl-photo set aside") or deleted from there, and only where no camera wrote
# the capture time of both the file and the output it would write over (film
# scans: no time, or one given to the whole roll). That output can be the only
# copy of an older photo, so it must be proven that the two are one photo:
# the JXL was made from that TIFF, the TIFF was decoded from that very JXL, or
# they are the same picture.
# Likeness is no proof. Not proven, also a photo that was only edited since:
# "refuse"  - nothing is written, both files stay, the run ends with exit 1.
# "replace" - the older one is written over; the log names each (WARNING).
# Two different capture times are never replaced so. Per run:
# --undated-other-scene. Not taken from the settings overlay. Details:
# docs/behavior_and_limitations.md, "Another photo of the same name".

EXIFTOOL_IGNORE_MINOR = False
# What to do when exiftool refuses to write a TIFF over an error it calls
# "minor" - in practice maker notes it cannot parse (an old phone's JPEG,
# say): the EXIF copy lands, and every later write to that TIFF is refused.
# False (default) - the file is an ERROR, its JXL stays, and the end of the
#   run lists such files and names this setting.
# True - exiftool runs with -m: it writes anyway and carries the block it
#   could not read over AS IT IS, without checking it (that block may be
#   unusable in the TIFF; the rest of the metadata is copied as usual).
#   Never together with --delete-source: that run exits 2.
# Per run: --exiftool-ignore-minor. Not taken from the settings overlay.

ALLOW_INCOMPLETE_GROUPS = False
# [DELETE_SOURCE only] Delete the JXLs of a multi-page split even when pages of
# it are MISSING (see PAGES_PREFIX).
#
# The default refuses, because the refusal is the only thing standing between a
# partial split and permanent loss: the TIFF written from the pages that DID
# arrive is perfectly valid, so no integrity check, round-trip or checksum can
# tell it is short, and once the JXLs are gone the missing page has nowhere left
# to come from.
#
# The override exists because "a page is missing" is sometimes just true and
# already known: the JXL was lost, and the user wants the TIFF built from what
# survives rather than a folder that can never be archived. Turning it on never
# changes what gets DECODED — an incomplete group is decoded either way, and the
# warning naming the missing pages is printed either way. It only stops the
# delete gate from keeping the sources.

DELETE_SKIPPED = False
# [DELETE_SOURCE only] Also delete sources whose output ALREADY EXISTS — the
# groups this run reports as SKIP.
#
# Without it a decode-and-replace run can never be finished: if one delete failed
# (locked file, antivirus, an interrupted run), that JXL is skipped on every
# later run — and a skip blocks the delete — so it stays until the whole library
# is re-decoded with --overwrite.
#
# A SKIP proves far less than a conversion. A conversion means "this run wrote
# the TIFF AND it passed the integrity check". A skip means only "a file with
# that NAME exists and its mtime is not older than the newest JXL in the group",
# and mtime is not content: it reads "newer" after a copy, a backup restore, a
# cloud sync or a touch, and says nothing about whether that TIFF came from
# THESE JXLs.
#
# So a skipped source is never deleted on the timestamp: the output must still
# exist and pass _verify_tiff_integrity, the same structural floor a freshly
# written TIFF gets. There is deliberately no "just delete it" mode.
#
# NOTE: unlike the encoder, this script has no --verify-roundtrip. Its output is
# the product of a pipeline with several knobs (--depth, --depth-policy,
# --matrix/--basic/--none, --target-icc, plus the appended JPEG preview page), so
# re-deriving it to compare would reject perfectly good archives whenever the
# settings differ from the run that made them.

DELETE_SOURCE = False
# Delete source JXL after successful decode, in ANY mode.
# WARNING: irreversible

DELETE_CONFIRM = True
# Require interactive confirmation before deleting, in every mode (DELETE_SOURCE or --delete-source; --delete-confirm-off turns it off for a run).

PIL_MAX_IMAGE_PIXELS = None
# PIL's decompression bomb protection limit (prevents DOS attacks with malicious images).
# None  -> Disable the limit completely (recommended for trusted local files/panoramas)
# N     -> Maximum number of pixels (e.g., 500_000_000 for ~500MP limit)
Image.MAX_IMAGE_PIXELS = PIL_MAX_IMAGE_PIXELS

# ICC Color Management
CLEANUP_XMP_ICC_MARKER = True
# Remove the ICC copy from the TIFF's XMP after extraction: the
# jxlphoto-iccprofile token in dc:Relation, and the ICC:base64 marker in XMP
# CreatorTool of JXLs written up to v2.18.x (the TIFF has its ICC tag)

USE_MATRIX_MODE = False
# Use Matrix decode mode (linear + LittleCMS color transform)

FORCE_NONE_MODE = False
# Force None mode (no ICC handling at all)

FORCE_BASIC_MODE = False
# Force Basic mode (use ICC from JXL if available, no XMP handling)

# ─────────────────────────────────────────────
# USER SETTINGS - MODES CONFIGURATION
# ─────────────────────────────────────────────

# || MODE 0 SETTINGS ||
# No settings needed. Single file or flat directory output.
# py jxl_tiff_decoder.py input.jxl
# py jxl_tiff_decoder.py input_dir/

# || MODE 1 SETTINGS ||
CONVERTED_TIFF_FOLDER = "converted_tiff"
# [MODE 1] Subfolder created inside each JXL folder
# Example: .../JXL_FOLDER/converted_tiff/photo.tif

# || MODE 2 SETTINGS ||
# No settings needed. Flat output to specified directory.
# py jxl_tiff_decoder.py input_dir/ output_dir/ --mode 2

# || MODE 3 SETTINGS ||
TIFF_FOLDER_NAME = "TIFF_16bits"
# [MODE 3] Subfolder created inside each JXL folder
# Example: .../JXL_FOLDER/TIFF_16bits/photo.tif

# || MODE 4 SETTINGS ||
JXL_SUFFIX_TO_REPLACE = "JXL"
TIFF_SUFFIX_REPLACE = "TIFF"
# [MODE 4] Replaces JXL_SUFFIX_TO_REPLACE with TIFF_SUFFIX_REPLACE in folder name
# Case-insensitive
# Example: C1_Export_1_JXL → C1_Export_1_TIFF

# || MODE 5 SETTINGS ||
# Sibling folder next to each JXL folder
# Example: .../TIFF_FOLDER_NAME/photo.tif (uses TIFF_FOLDER_NAME above)

# || MODES 6 and 7 SETTINGS ||
EXPORT_MARKER = "_EXPORT"
EXCLUDE_FOLDERS: tuple = ()   # folder names left out of discovery, e.g. ("_EXPORT", "temp")
EXPORT_TIFF_FOLDER = "16B_TIFF"
EXPORT_JXL_SUBFOLDER = ""
# [MODE 6/7] Uses EXPORT_MARKER as an anchor in the path
# All TIFFs go into EXPORT_MARKER/EXPORT_TIFF_FOLDER/
# Mode 6: processes ALL JXLs inside EXPORT_MARKER recursively (ignores JXLs outside)
# Mode 7: only processes JXLs inside a specific subfolder of EXPORT_MARKER
#
# Example (mode 7, EXPORT_JXL_SUBFOLDER = "JXL"):
# EXPORT_MARKER/JXL/photo.jxl → EXPORT_MARKER/EXPORT_TIFF_FOLDER/photo.tif

# || MODE 8 SETTINGS ||
# No extra settings. In-place recursive conversion.
# Example: .../session/photo.jxl → .../session/photo.tif
# Controlled by DELETE_SOURCE above.

# ─────────────────────────────────────────────
# SAFETY SETTINGS
# ─────────────────────────────────────────────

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
    "DJXL_OUTPUT_DEPTH": ("choice", 8, 16),
    "TIFF_COMPRESSION": ("choice", "uncompressed", "lzw", "zip"),
    "ADD_JPEG_PREVIEW": ("bool",),
    "JPEG_PREVIEW_SIZE": ("int", 16, 4096),
    "THUMBNAIL_HANDLING": ("choice", "ignore", "include", "generate"),
    "THUMBNAIL_SUFFIX": ("name",),
    "RECONSTRUCT_MULTIPAGE": ("bool",),
    "DEPTH_POLICY": ("choice", "force16", "preserve_thumbnails", "preserve_original"),
    "DJXL_TIMEOUT": ("int", 1, None),
    "EXIFTOOL_TIMEOUT": ("int", 1, None),
    "EXIFTOOL_STAY_OPEN": ("bool",),
    "EXIFTOOL_BATCH_STALL": ("int", 1, None),
    "EXIFTOOL_BATCH_TIMEOUT": ("int", 1, None),
    "TEMP_DIR": ("path?",),
    "TEMP2_DIR": ("path?",),
    "VERIFY_STAGING_COPY": ("bool",),
    "CLEANUP_XMP_ICC_MARKER": ("bool",),
    "CONVERTED_TIFF_FOLDER": ("name",),
    "TIFF_FOLDER_NAME": ("name",),
    "JXL_SUFFIX_TO_REPLACE": ("name",),
    "TIFF_SUFFIX_REPLACE": ("name",),
    "EXPORT_MARKER": ("name",),
    "EXPORT_TIFF_FOLDER": ("name",),
    "EXPORT_JXL_SUBFOLDER": ("name?",),
}
# Settings computed from another one: they follow it (see _apply_settings_overlay).
_OVERLAY_DERIVED = {"EXIFTOOL_TIMEOUT": "DJXL_TIMEOUT"}
_SETTINGS_OVERLAY = _apply_settings_overlay(globals(), "jxl_tiff_decoder", _OVERLAY_SETTINGS,
                                            _OVERLAY_DERIVED)

SCRIPT_DIR = Path(__file__).parent
# JXLPHOTO_LOG_DIR (environment variable) moves the log folders elsewhere —
# the test suite and the real-photo battery set it so their runs never
# land in Logs\ next to the scripts.
LOG_DIR = (Path(os.environ["JXLPHOTO_LOG_DIR"]) if os.environ.get("JXLPHOTO_LOG_DIR")
           else SCRIPT_DIR / "Logs") / Path(__file__).stem
_LOGGER_NAME = "jxl_decode"        # setup_logger (jxl_photo_common) reads it
logger = logging.getLogger(_LOGGER_NAME)
counter_lock = threading.Lock()
_counter = {"done": 0, "total": 0}
# What the deletion actually did. Module-level because the delete gate lives in
# process_group while main() owns the summary — without this the most
# destructive thing the tool does never reached emit_summary_json.
#
# "kept", like "deleted", counts SOURCES (JXL files preserved), in EVERY gate
# branch — the summary line says "file(s)": a branch that counted the group
# instead of its JXLs understated what survived (round 43, D-6).
_delete_stats = {"deleted": 0, "deleted_archived": 0, "kept": 0}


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
SUMMARY_MAX_FAILURES = 200


def _log_failure_recap(*a, **k): return _common._log_failure_recap(_G, *a, **k)


def _log_edited_replaced(*a, **k): return _common._log_edited_replaced(_G, *a, **k)


def emit_summary_json(enabled, *, ok, overwritten, skipped, errors, log_file,
                      extras=None, failures=None, dry_run=False):
    """Print one JSON line the wrapper can aggregate. No-op without the flag.

    `extras` is a plain label -> count map so the wrapper can render
    script-specific stats without knowing what they mean. `failures` is a list
    of (file, reason) pairs. `dry_run` marks counts as "would have". Without
    the flag the failed files are named once more at the end of the log
    (_log_failure_recap). The edited TIFFs an --overwrite replaced are named
    again either way (_log_edited_replaced, A-059).
    """
    _log_edited_replaced("TIFFs")
    _log_codesum_none()
    _log_metadata_summary()
    # Round 126: the list of every source that is not a perfect output.
    _np = _finish_not_perfect(failures or (), dry_run=dry_run, summary=enabled)
    if not enabled:
        _log_failure_recap(failures)
        _common._links_end(_G)
        return
    _links = _common._links_end(_G)
    failures = failures or []
    payload = {
        "script": Path(__file__).stem,
        "ok": ok,
        "overwritten": overwritten,
        "skipped": skipped,
        "errors": errors,
        "dry_run": dry_run,
        **_metadata_summary_keys(),
        "extras": {k: v for k, v in {**(extras or {}), **_common._links_counts(_G)}.items() if v},
        "failures": [{"file": f, "reason": r} for f, r in failures[:SUMMARY_MAX_FAILURES]],
        "failures_truncated": len(failures) > SUMMARY_MAX_FAILURES,
        **_np,
        **_links,
        "log": str(log_file),
    }
    try:
        # Straight to stdout, not through the logger: the timestamp prefix and
        # the log file copy would both be noise.
        print(SUMMARY_PREFIX + json.dumps(payload, ensure_ascii=False), flush=True)
    except Exception:
        pass  # a summary line must never take down a finished run


def next_count(*a, **k): return _common.next_count(_G, *a, **k)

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

def confirm_deletion_jxl():
    """Interactive confirmation before deleting source JXLs"""
    from datetime import datetime as _dt
    print("\n\n")
    print(" [!] WARNING -- DELETE_SOURCE is enabled")
    print(" Source JXLs will be deleted after successful decode.")
    print(" This deletion is IRREVERSIBLE.")
    now = _dt.now()
    token = now.strftime("%H%M")
    print(f" Current time: {now.strftime('%H:%M')} > to confirm, type: {token}")
    print()
    try:
        answer = input(" > ").strip()
    except (EOFError, KeyboardInterrupt):
        answer = ""
    if answer == token:
        print(" Confirmed. Source JXLs will be deleted after successful decode.\n")
        return True
    else:
        print(" Cancelled. No files will be deleted.\n")
        return False

# ═══════════════════════════════════════════════════════════════════════════════
# ICC EXTRACTION
# ═══════════════════════════════════════════════════════════════════════════════

def extract_icc_from_xmp(jxl_path):
    """
    The original ICC profile the encoder carried in XMP: the
    jxlphoto-iccprofile token in dc:Relation, else (JXLs written up to
    v2.18.x) the ICC:<base64> segment of CreatorTool. Returns ICC bytes, or
    None when the read SUCCEEDED and found none. A read that fails raises:
    "cannot tell" is not "no profile" (#563's rule; rc8, Fable's L1 — it was
    swallowed, the TIFF of a "skip" master came out with no ICC tag, OK, and
    --delete-source deleted the JXL; the transcoder and the recompressor
    already raise on the same read). The group is then an error, its JXLs kept.
    """
    try:
        creator, tokens = _read_creator_and_relation(Path(jxl_path))
        return _carried_icc(creator, tokens)
    except Exception as e:
        raise RuntimeError(f"the profile this JXL carries in XMP could not be read "
                           f"({e}) — nothing proves which profile its TIFF should "
                           f"get") from e


_xmp_icc_from_creator_tool = _common._xmp_icc_from_creator_tool


_carried_icc = _common._carried_icc


def _read_creator_and_relation(*a, **k): return _common._read_creator_and_relation(_G, *a, **k)


def _xmp_icc_jxls_batch(jxls: list) -> set:
    """normcased paths of the JXLs whose XMP carries an ICC profile (the
    jxlphoto-iccprofile token, or CreatorTool in JXLs written up to v2.18.x)
    — the files a --basic decode would KEEP when djxl's profile
    differs. Dry-run preview only (the real run decides per file, after
    the decode); a batch that cannot be read counts its files in (the
    preview must not promise a deletion it cannot rule out)."""
    found = set()

    def on_data(chunk, r, data):
        for entry in data:
            if entry.get("Error"):
                # No answer (an XMP ExifTool could not parse too, R2): counted
                # in, like a batch that failed.
                found.add(os.path.normcase(str(Path(entry.get("SourceFile", "")))))
                continue
            _rel = entry.get("Relation")
            _toks = [] if _rel is None else (_rel if isinstance(_rel, list) else [_rel])
            if _carried_icc(str(entry.get("CreatorTool") or ""), _toks):
                found.add(os.path.normcase(str(Path(entry.get("SourceFile", "")))))

    def unread(chunk, _why):
        found.update(os.path.normcase(str(j)) for j in chunk)

    _exiftool_batch(jxls, ("-j", "-b", "-XMP-xmp:CreatorTool", "-XMP-dc:Relation",
                           "-charset", "FileName=UTF8", "-charset", "UTF8"),
                    "Profile markers", on_data, on_no_output=unread, on_error=unread)
    return found

def extract_icc_native(jxl_path, tmp_dir):
    """Extract ICC profile directly from JXL (for lossless files).
    Returns ICC bytes or None.
    NOTE: -o must come BEFORE the input file (exiftool is order-sensitive;
    the reversed order fails with 'No writable tags set'). Some exiftool
    versions do not expose ICC_Profile from JXL at all — this is a
    best-effort fallback; the XMP blob (encoder) is the primary path.
    """
    try:
        icc_path = tmp_dir / "native.icc"
        # exiftool -o REFUSES to overwrite an existing file, and tmp_dir is
        # shared by every page of a group: without unlinking first, page N
        # silently read page N-1's profile. Check the return code too —
        # ignoring it turned that stale file into a "successful" extraction.
        try:
            icc_path.unlink()
        except OSError:
            pass
        r = _run_exiftool_argfile(
            ["-o", str(icc_path), "-b", "-ICC_Profile", str(jxl_path)], timeout=EXIFTOOL_TIMEOUT
        )
        if r.returncode == 0 and icc_path.exists() and icc_path.stat().st_size > 128:
            data = icc_path.read_bytes()
            # Validate the ICC magic number 'acsp' at header offset 36-39.
            if data[36:40] == b"acsp":
                return data
    except Exception as e:
        logger.debug(f"Native ICC extraction failed: {e}")
    return None

def get_source_icc(jxl_path, tmp_dir):
    """Get ICC profile from JXL, trying XMP first then native.
    Returns (icc_bytes, source) tuple or (None, None).
    """
    icc = extract_icc_from_xmp(jxl_path)
    if icc:
        return icc, "xmp"
    icc = extract_icc_native(jxl_path, tmp_dir)
    if icc:
        return icc, "native"
    return None, None

_generated_srgb_icc = _common._generated_srgb_icc


def load_target_icc(path):
    """Load target ICC profile from file path or built-in alias.

    Built-in alias: sRGB only (PIL's ImageCms.createProfile only supports sRGB/LAB/XYZ).
    Returns ICC bytes or None.
    """
    if not path:
        return None

    # Built-in aliases
    aliases = {
        'srgb': 'sRGB',
    }
    key = str(path).strip().lower()
    if key in aliases:
        if not ImageCms:
            logger.error("ImageCms (Pillow) is required for built-in ICC profiles")
            return None
        try:
            # The toolkit's generated sRGB, with its FIXED creation date
            # (#685): made fresh, Pillow's carries the moment it was made, and
            # two identical TIFFs decoded on different days differed in it.
            return _generated_srgb_icc()
        except Exception as e:
            logger.error(f"Failed to create built-in ICC profile '{path}': {e}")
            return None

    p = Path(path)
    if not p.exists():
        logger.error(f"Target ICC not found: {path}")
        return None
    try:
        return p.read_bytes()
    except Exception as e:
        logger.error(f"Failed to load target ICC: {e}")
        return None

def analyze_icc_profile(icc_data):
    """Analyze ICC profile data to identify color space.
    Returns: 'prophoto', 'adobe', 'srgb', '2020', 'p3', or 'unknown'
    """
    if len(icc_data) < 128:
        return 'unknown'

    try:
        # Read profile description from ICC header+tag area
        data_str = icc_data[:512].decode('ascii', errors='ignore').lower()

        if 'prophoto' in data_str or 'kodak' in data_str or 'romm' in data_str:
            return 'prophoto'
        elif 'srgb' in data_str:
            return 'srgb'
        elif 'adobe' in data_str and 'rgb' in data_str:
            return 'adobe'
        elif '2020' in data_str or 'bt2020' in data_str or 'rec.2020' in data_str:
            return '2020'
        elif 'p3' in data_str or 'display p3' in data_str or 'dci-p3' in data_str:
            return 'p3'
    except Exception:
        pass

    return 'unknown' 

# ═══════════════════════════════════════════════════════════════════════════════
# DECODE STRATEGY
# ═══════════════════════════════════════════════════════════════════════════════

def select_decode_strategy(has_original_icc=False):
    """
    Select decode strategy based on ICC presence and mode flags.

    Three modes available:
    - Roundtrip: Default when ICC present. djxl auto + original ICC attachment.
                 Best for files converted with jxl_tiff_encoder.py
    - None: No ICC handling. djxl auto only, output has no ICC profile.
            For consumer JXLs without embedded ICC
    - Basic: Default when no XMP ICC. djxl auto + ICC from JXL (if present).
             Preserves ICC generated by djxl
    - Matrix: Linear decode + LittleCMS transformation.
              For special color space conversion needs

    Returns: (mode, reason) tuple
             mode: 'roundtrip', 'none', 'basic', or 'matrix'
             reason: human-readable explanation
    """
    # Matrix mode override (for special color conversion needs)
    if USE_MATRIX_MODE:
        return 'matrix', "Matrix mode (linear + LittleCMS transform)"

    # Force none mode (ignore all ICC)
    if FORCE_NONE_MODE:
        return 'none', "None mode (no ICC handling)"

    # Force basic mode (use JXL ICC, ignore XMP)
    if FORCE_BASIC_MODE:
        return 'basic', "Basic mode (ICC from JXL)"

    # Default logic: XMP ICC present >Roundtrip, native ICC >Basic, no ICC >None
    if has_original_icc:
        return 'roundtrip', "Roundtrip mode (ICC from XMP + djxl auto)"
    else:
        return 'basic', "Basic mode (djxl auto + native ICC if present)"

# ═══════════════════════════════════════════════════════════════════════════════
# DECODING
# ═══════════════════════════════════════════════════════════════════════════════

_JXLINFO_NOTES = set()
# The last answers of _jxlinfo_text, keyed by (path, size, mtime): one file is
# asked several times in a row (colour, orientation, delete gate).
_JXLINFO_CACHE = {}
_JXLINFO_CACHE_LOCK = threading.Lock()
_JXLINFO_CACHE_MAX = 256


def _jxlinfo_text(*a, **k): return _common._jxlinfo_text(_G, *a, **k)


_codestream_orientation = _common._codestream_orientation


_codestream_head = _common._codestream_head


_header_orientation = _common._header_orientation


def _jxl_orientation(*a, **k): return _common._jxl_orientation(_G, *a, **k)


def _orientation_reset_args(*a, **k): return _common._orientation_reset_args(_G, *a, **k)


_reduced_by_integer_decode = _common._reduced_by_integer_decode


def _integer_decode_keep_reason(*a, **k): return _common._integer_decode_keep_reason(_G, *a, **k)


_INTEGER_DECODE_UNKNOWN = _common._INTEGER_DECODE_UNKNOWN


_jbrd_box_state = _common._jbrd_box_state


# Round 115 (U-04): the master's integrity record (jxlphoto-codesum).
CODESUM_PREFIX = _common.CODESUM_PREFIX
TAGBOX_PREFIX = _common.TAGBOX_PREFIX
def _codesum_problem(*a, **k): return _common._codesum_problem(_G, *a, **k)
def _codesum_refusal(*a, **k): return _common._codesum_refusal(_G, *a, **k)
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
def _dry_run_replaced(*a, **k): return _common._dry_run_replaced(_G, *a, **k)


def _codesum_why(jxl_path):
    """Why this JXL must not be decoded nor deleted on the strength of its
    TIFF (_codesum_refusal: its codestream is not the one its integrity
    record names, or cannot be checked), or None. Its tokens come from this
    run's batch read (_codesum_tokens_by_jxl) when it answered for the file,
    else they are read now."""
    return _codesum_refusal(
        jxl_path, _codesum_tokens_by_jxl.get(os.path.normcase(str(jxl_path))))


_djxl_icc_args = _common._djxl_icc_args


_icc_a2b_only = _common._icc_a2b_only
_header_lossy_icc_blob = _common._header_lossy_icc_blob


_decoded_in_original_space = _common._decoded_in_original_space


_png_has_alpha = _common._png_has_alpha


def decode_auto_png(jxl_path, output_png, extra_args=None):
    """
    Decode JXL using djxl auto mode to PNG format.
    Returns True on success.
    Raises RuntimeError on failure.
    """
    cmd = ["djxl", str(jxl_path), str(output_png)] + list(extra_args or [])
    r = _run_captured(cmd, DJXL_TIMEOUT)
    if r.returncode != 0:
        err = _stderr_tail(r.stderr)
        raise RuntimeError(f"djxl auto failed: {err}")
    return True

def extract_icc_from_png(png_path):
    """
    Extract ICC profile from PNG file using PIL.
    Returns ICC bytes or None.
    """
    try:
        with Image.open(png_path) as img:
            icc = img.info.get('icc_profile')
            if icc:
                return icc
    except Exception as e:
        logger.debug(f"PNG ICC extraction failed: {e}")
    return None

def _planes_from_array(arr, target_depth=16):
    """(pixels, alpha|None) from the array of a decoded image (imagecodecs'
    PNG decode, or _pam_array's PAM of the same decode): grey stays 2D, 8-bit
    widened to 16 (*257) or 16-bit rounded to 8 to reach target_depth."""
    if arr.ndim == 2 or (arr.ndim == 3 and arr.shape[2] == 1):
        # Grayscale — keep it 2D so single-channel JXLs decode back to
        # single-channel TIFF pages instead of being expanded to RGB.
        if arr.ndim == 3:
            arr = arr[:, :, 0]
        if target_depth == 16 and arr.dtype == np.uint8:
            arr = arr.astype(np.uint16) * 257
        elif target_depth == 8 and arr.dtype == np.uint16:
            arr = np.rint(arr / 257).astype(np.uint8)
        return arr, None
    elif arr.ndim == 3 and arr.shape[2] == 2:
        # Grayscale + alpha (PNG color type 4): return 2D gray + alpha
        gray = arr[:, :, 0]
        alpha = arr[:, :, 1]
        if target_depth == 16 and gray.dtype == np.uint8:
            gray = gray.astype(np.uint16) * 257
            alpha = alpha.astype(np.uint16) * 257
        elif target_depth == 8 and gray.dtype == np.uint16:
            gray = np.rint(gray / 257).astype(np.uint8)
            alpha = np.rint(alpha / 257).astype(np.uint8)
        return gray, alpha
    elif arr.ndim == 3 and arr.shape[2] in (3, 4):
        rgb = arr[:, :, :3]
        alpha = arr[:, :, 3] if arr.shape[2] == 4 else None
        if target_depth == 16 and rgb.dtype == np.uint8:
            rgb = rgb.astype(np.uint16) * 257
        elif target_depth == 8 and rgb.dtype == np.uint16:
            rgb = np.rint(rgb / 257).astype(np.uint8)
        if alpha is not None:
            if target_depth == 16 and alpha.dtype == np.uint8:
                alpha = alpha.astype(np.uint16) * 257
            elif target_depth == 8 and alpha.dtype == np.uint16:
                alpha = np.rint(alpha / 257).astype(np.uint8)
        return rgb, alpha
    else:
        # Unexpected shape from imagecodecs — fail loudly (per-file error)
        # instead of silently degrading through the PIL fallback.
        raise ValueError(f"Unsupported PNG array shape from imagecodecs: {arr.shape}")


def _decode_planes_in_memory(jxl_path, extra_args, target_depth):
    """(pixels, alpha|None) of djxl's decode at the file's own depth, read from
    a PAM on stdout (#681) — the arrays read_png_to_numpy gives for the PNG
    decode_auto_png writes (the same arrays, 117 of 117 real masters, #673),
    without that PNG: 232 MB in TEMP_DIR, 8.5 s of libpng deflate inside djxl
    and 1.4 s to read it back for a 45 MP master, more than half of a decode.
    None when the caller must decode to the PNG, as before: a PAM _pam_array
    cannot carry (12-bit), or a djxl that failed (the PNG route then reports
    its own error). A djxl that times out raises, as the PNG route's did — it
    is not given a second full timeout."""
    try:
        r = _run_to_memory(["djxl", str(jxl_path), "-", "--output_format=pam"]
                           + list(extra_args or []), DJXL_TIMEOUT)
    except OSError:
        return None
    if r.returncode != 0 or not r.stdout:
        return None
    arr = _pam_array(r.stdout)
    if arr is None:
        return None
    return _planes_from_array(arr, target_depth)


_pam_array = _common._pam_array


def read_png_to_numpy(png_path, target_depth=16):
    """
    Read PNG file and convert to numpy array.
    Handles 8-bit and 16-bit RGB/RGBA.
    Scales 8-bit to 16-bit when target_depth=16.

    Uses imagecodecs when available because PIL cannot faithfully read
    16-bit RGB/RGBA PNGs (it returns uint8 data even for 16-bit files).
    """
    # Try imagecodecs first for faithful 16-bit RGB/RGBA support.
    # Only the DECODE call lives in this try: an unexpected array shape is a
    # hard error (unsupported/corrupt PNG) and must NOT fall through to the
    # 8-bit PIL path silently.
    arr = None
    imagecodecs_unusable = False
    try:
        import imagecodecs
        arr = imagecodecs.png_decode(Path(png_path).read_bytes())
    except ImportError:
        imagecodecs_unusable = True
    except Exception as e:
        # A failed decode (MemoryError, unsupported PNG variant, version
        # mismatch) leaves us exactly as helpless as a missing import: the only
        # remaining reader is PIL, which downgrades 16-bit RGB/RGBA to 8-bit.
        # Flag it as unusable so the IHDR hard-fail below also runs here,
        # instead of degrading precision behind a warning.
        imagecodecs_unusable = True
        logger.warning(f"imagecodecs png_decode failed ({e}); falling back to PIL.")

    if imagecodecs_unusable and target_depth == 16:
        # Without imagecodecs, PIL silently quantizes 16-bit RGB/RGBA/LA PNGs
        # to 8-bit — the output TIFF would still be "16-bit" but with degraded
        # data, breaking the 16-bit fidelity promise. Detect it from the IHDR
        # and fail loudly instead of degrading in silence.
        try:
            # Only the 26-byte signature+IHDR is needed; reading the whole file
            # would allocate hundreds of MB per worker on large 16-bit PNGs —
            # in exactly the low-resource scenario that got us here.
            with open(png_path, 'rb') as f:
                head = f.read(26)
            if (len(head) == 26 and head[:8] == b'\x89PNG\r\n\x1a\n'
                    and head[24] == 16 and head[25] in (2, 4, 6)):
                raise RuntimeError(
                    "imagecodecs is required for faithful 16-bit RGB/RGBA decoding "
                    "(PIL would degrade to 8-bit). Install it: pip install imagecodecs")
        except RuntimeError:
            raise
        except Exception:
            pass
        logger.warning("imagecodecs unavailable; falling back to PIL.")

    if arr is not None:
        return _planes_from_array(arr, target_depth)

    with Image.open(png_path) as img:
        # Handle 16-bit modes (I;16, I) - return as 2D uint16 grayscale
        if img.mode in ('I;16', 'I'):
            arr = np.array(img)
            if arr.dtype == np.int32:
                # PIL I mode returns int32, convert to uint16
                arr = arr.astype(np.uint16)
            # Downscale to 8-bit if requested
            if target_depth == 8 and arr.dtype == np.uint16:
                arr = np.rint(arr / 257).astype(np.uint8)
            # Keep grayscale 2D (no RGB expansion)
            return arr, None
        elif img.mode == 'L':
            # 8-bit grayscale — keep 2D
            arr = np.array(img)
            if target_depth == 16:
                arr = arr.astype(np.uint16) * 257
            return arr, None
        elif img.mode == 'LA':
            # Grayscale + alpha — keep both channels
            arr = np.array(img)
            gray, alpha = arr[:, :, 0], arr[:, :, 1]
            if target_depth == 16:
                gray = gray.astype(np.uint16) * 257
                alpha = alpha.astype(np.uint16) * 257
            return gray, alpha
        elif img.mode == 'RGBA':
            arr = np.array(img)
            rgb = arr[:, :, :3]
            alpha = arr[:, :, 3]
        elif img.mode == 'RGB':
            rgb = np.array(img)
            alpha = None
        else:
            rgb_img = img.convert('RGB')
            rgb = np.array(rgb_img)
            alpha = None

        # Scale 8-bit → 16-bit when writing 16-bit TIFF, or 16-bit → 8-bit when
        # writing 8-bit TIFF.
        if target_depth == 16 and rgb.dtype == np.uint8:
            rgb = rgb.astype(np.uint16) * 257  # 0-255 → 0-65535
        elif target_depth == 8 and rgb.dtype == np.uint16:
            rgb = np.rint(rgb / 257).astype(np.uint8)
        if alpha is not None:
            if target_depth == 16 and alpha.dtype == np.uint8:
                alpha = alpha.astype(np.uint16) * 257
            elif target_depth == 8 and alpha.dtype == np.uint16:
                alpha = np.rint(alpha / 257).astype(np.uint8)

        return rgb, alpha

def decode_rec2020_linear(jxl_path, output_ppm, icc_out_path):
    """
    Decode JXL to Rec.2020 linear color space.
    Also extracts ICC profile generated by djxl for verification.
    Format inferred from .ppm extension — do NOT pass --output_format flag.
    Raises RuntimeError on failure.
    """
    cmd = [
        "djxl", str(jxl_path), str(output_ppm),
        "--color_space=RGB_D65_202_Per_Lin",   # libjxl token for Rec.2020/BT.2100 primaries is "202"
        f"--icc_out={icc_out_path}",
    ]
    r = _run_captured(cmd, DJXL_TIMEOUT)
    if r.returncode != 0:
        err = _stderr_tail(r.stderr)
        raise RuntimeError(f"djxl Rec.2020 failed: {err}")
    return True

def read_ppm_to_numpy(ppm_path):
    """
    Read PPM/PGM file and convert to numpy array.
    Supports P6 (RGB) and P5 (grayscale) with 8-bit or 16-bit depth.
    Validates that file is complete (not truncated).

    Returns a uint16 array that is ALWAYS 3-channel: this feeds matrix mode
    only, whose LittleCMS transform is RGB-only, so a P5 grayscale page is
    expanded to RGB. Grayscale pages therefore come back as 3-channel RGB in
    matrix mode — like the alpha and 8-bit-precision losses, that is a
    known matrix-mode limitation; roundtrip/basic/none keep grayscale 2D via
    read_png_to_numpy().
    """
    with open(ppm_path, 'rb') as f:
        # Read header tokens, skipping comment-only lines/inline comments, until
        # we have magic, width, height and maxval. The magic line may carry
        # MORE tokens on the same line (single-line headers like
        # "P6 640 480 65535\n" are valid PNM), and may itself contain an
        # inline comment ("P6 # note\n").
        tokens = []
        for part in f.readline().strip().split():
            if part.startswith(b'#'):
                break
            tokens.append(part)
        while len(tokens) < 4:
            line = f.readline()
            if not line:
                break
            for part in line.strip().split():
                if part.startswith(b'#'):
                    break
                tokens.append(part)
        if len(tokens) < 4:
            raise ValueError(f"Invalid PPM header: could not read magic/width/height/maxval from {ppm_path}")
        magic = tokens[0]
        if magic not in (b'P6', b'P5'):
            raise ValueError(f"Unsupported PPM/PGM format: {magic}")
        width = int(tokens[1])
        height = int(tokens[2])
        maxval = int(tokens[3])

        raw = f.read()

        # Validate data size (prevent truncated PPM from djxl crash)
        bytes_per_pixel = 1 if maxval <= 255 else 2
        channels = 3 if magic == b'P6' else 1
        expected_size = width * height * channels * bytes_per_pixel
        
        if len(raw) < expected_size:
            raise RuntimeError(
                f"PPM file truncated: expected {expected_size} bytes, got {len(raw)}. "
                f"djxl may have crashed during decoding."
            )
        if len(raw) > expected_size:
            # Trim extra data (just in case)
            raw = raw[:expected_size]

        if magic == b'P6':
            # RGB
            if maxval <= 255:
                pixel_data = np.frombuffer(raw, dtype=np.uint8)
                img = pixel_data.reshape((height, width, 3))
                img = img.astype(np.uint16) * 257   # 0-255 → 0-65535
            else:
                pixel_data = np.frombuffer(raw, dtype=np.dtype('>u2')).astype(np.uint16)
                img = pixel_data.reshape((height, width, 3))
            return img

        else:  # P5 — grayscale (djxl emits this for grayscale JXLs)
            if maxval <= 255:
                pixel_data = np.frombuffer(raw, dtype=np.uint8)
                img = pixel_data.reshape((height, width)).astype(np.uint16) * 257
            else:
                pixel_data = np.frombuffer(raw, dtype=np.dtype('>u2')).astype(np.uint16)
                img = pixel_data.reshape((height, width))
            # Expand grayscale → RGB: the matrix-mode ICC transform downstream
            # is RGB-only. Say so instead of silently tripling the page size.
            logger.info(" >Matrix mode note: grayscale page expanded to RGB (PPM path); "
                        "use roundtrip/basic/none to keep it single-channel")
            return np.stack([img, img, img], axis=2)

# ═══════════════════════════════════════════════════════════════════════════════
# COLOR TRANSFORMATION (MATRIX MODE)
# ═══════════════════════════════════════════════════════════════════════════════

def extract_trc_from_icc(icc_bytes):
    """
    Extract TRC (Tone Response Curve) from ICC profile.

    The TRC defines how pixel values are transformed from linear to perceptual space.
    Most RGB profiles use the same curve for all channels (shared TRC).

    Returns: ('gamma', value) or ('lut', [array of values]) or None if failed
    """
    if len(icc_bytes) < 128:
        return None

    try:
        # ICC profile header is 128 bytes, tag table starts at offset 128
        # Tag table format: 4 bytes tag count, then 12 bytes per tag (signature, offset, size)
        tag_count = struct.unpack_from('>I', icc_bytes, 128)[0]

        # Look for rTRC, gTRC, bTRC (red, green, blue Tone Response Curves)
        # Assume they are equal (RGB shares same curve in most profiles)
        # kTRC is for grayscale profiles
        trc_tags = {
            'rTRC': 0x72545243,  # 'rTRC' in hex
            'gTRC': 0x67545243,  # 'gTRC' in hex
            'bTRC': 0x62545243,  # 'bTRC' in hex
            'kTRC': 0x6B545243   # 'kTRC' for grayscale
        }

        curves = {}

        for i in range(tag_count):
            # Each tag entry is 12 bytes: 4-byte signature, 4-byte offset, 4-byte size
            offset = 128 + 4 + (i * 12)
            if offset + 12 > len(icc_bytes):
                break

            sig, idx, size = struct.unpack_from('>4sII', icc_bytes, offset)
            sig_int = struct.unpack('>I', sig)[0]

            for name, val in trc_tags.items():
                if sig_int == val:
                    data_offset = idx
                    if data_offset + 8 > len(icc_bytes):
                        continue

                    curve_type = icc_bytes[data_offset:data_offset+4]

                    if curve_type == b'para':
                        # Parametric curve type (modern profiles like ProPhoto)
                        # Type 0: Y = X^gamma (simple power law)
                        # Type 1: Y = (aX + b)^gamma (with offset)
                        # Type 2: Segmented curve (ProPhoto uses this)
                        func_type = struct.unpack_from('>H', icc_bytes, data_offset+8)[0]

                        if func_type == 0:
                            # Simple gamma: Y = X^gamma
                            # ICC spec: s15Fixed16Number (signed 16.16 fixed point)
                            gamma_fixed = struct.unpack_from('>i', icc_bytes, data_offset+12)[0]
                            gamma = gamma_fixed / 65536.0
                            curves[name] = ('gamma', gamma)
                        elif func_type == 1:
                            # Gamma with offset: Y = (aX + b)^gamma
                            # ICC spec: params start at +12; g is the FIRST param
                            # (s15Fixed16Number). (+16 holds 'a', not gamma.)
                            gamma_fixed = struct.unpack_from('>i', icc_bytes, data_offset+12)[0]
                            gamma = gamma_fixed / 65536.0
                            curves[name] = ('gamma', gamma)
                        elif func_type == 2:
                            # Segmented curve (ProPhoto uses type 2)
                            # Same layout: g at +12, then a, b, c, d, e
                            gamma_fixed = struct.unpack_from('>i', icc_bytes, data_offset+12)[0]
                            gamma = gamma_fixed / 65536.0
                            curves[name] = ('gamma', gamma)

                    elif curve_type == b'curv':
                        # Curve type: either gamma value or LUT
                        count = struct.unpack_from('>I', icc_bytes, data_offset+8)[0]

                        if count == 0:
                            # 0 entries = linear curve (gamma 1.0)
                            curves[name] = ('gamma', 1.0)
                        elif count == 1:
                            # 1 entry = simple gamma value (fixed point 8.8)
                            gamma_fixed = struct.unpack_from('>H', icc_bytes, data_offset+12)[0]
                            gamma = gamma_fixed / 256.0
                            curves[name] = ('gamma', gamma)
                        else:
                            # LUT with multiple points (large lookup table)
                            # Read up to 4096 points for performance
                            lut = []
                            for j in range(min(count, 4096)):
                                if data_offset + 12 + j*2 + 2 > len(icc_bytes):
                                    break
                                val = struct.unpack_from('>H', icc_bytes, data_offset+12 + j*2)[0]
                                lut.append(val / 65535.0)
                            curves[name] = ('lut', lut)

        # Return curve from first channel found (assume RGB shared)
        for ch in ['rTRC', 'gTRC', 'bTRC', 'kTRC']:
            if ch in curves:
                return curves[ch]

    except Exception as e:
        logger.debug(f"TRC extraction failed: {e}")

    return None




def _rec2020_d50_colorants():
    """The rXYZ/gXYZ/bXYZ columns of a linear Rec.2020 profile as an ICC
    profile states them: Rec.2020's primaries with its D65 white, adapted to
    the PCS's D50 with the Bradford matrix (ICC v4 Annex E)."""
    xy = np.array([[0.708, 0.292], [0.170, 0.797], [0.131, 0.046]])
    wp65 = np.array([0.3127 / 0.3290, 1.0, (1 - 0.3127 - 0.3290) / 0.3290])
    xyz = np.array([[x / y, 1.0, (1 - x - y) / y] for x, y in xy]).T
    m = xyz * np.linalg.solve(xyz, wp65)
    brad = np.array([[0.8951, 0.2664, -0.1614], [-0.7502, 1.7135, 0.0367],
                     [0.0389, -0.0685, 1.0296]])
    wp50 = np.array([0.9642, 1.0, 0.8249])
    adapt = np.linalg.inv(brad) @ np.diag((brad @ wp50) / (brad @ wp65)) @ brad
    return adapt @ m


def _is_linear_rec2020_profile(icc) -> bool:
    """True when `icc` is a matrix/shaper RGB profile of linear Rec.2020 —
    what --matrix asks djxl to decode into (A-033): every tone curve the
    identity and the colorants Rec.2020's (to 0.002). Anything else, or a
    profile that does not parse, is False."""
    ms = _matrix_shaper_profile(icc)
    if ms is None:
        return False
    matrix, curves = ms
    xs = np.array([0.0, 0.05, 0.25, 0.5, 0.75, 1.0])
    for kind, p in curves:
        if not np.allclose(_lcms_curve_forward(kind, p, xs), xs, atol=1e-3):
            return False
    return bool(np.allclose(matrix, _rec2020_d50_colorants(), atol=2e-3))


def apply_icc_transform(img_array, source_icc, target_icc, tmp_dir):
    """
    Apply ICC transformation: convert from source ICC to target ICC.
    Uses LittleCMS for matrix conversion, manual TRC application as fallback.
    Raises when it cannot (A-033): the pixels unchanged under the target's
    profile were an OK with the wrong colours.
    """
    if not target_icc:
        raise RuntimeError("--matrix: no target profile to convert to")

    try:
        # Extract TRC from target ICC
        trc = extract_trc_from_icc(target_icc)
        if not trc:
            logger.warning("Could not extract TRC from target ICC, using fallback gamma 2.2")
            trc = ('gamma', 2.2)

        curve_type, curve_data = trc
        logger.info(f" >Target TRC extracted: {curve_type}={curve_data if curve_type=='gamma' else 'LUT'}")

        # Try LittleCMS for matrix conversion
        lcms_success = False
        result_float = None

        if ImageCms and source_icc:
            try:
                tgt_path = tmp_dir / "target.icc"
                src_path = tmp_dir / "source.icc"
                tgt_path.write_bytes(target_icc)
                src_path.write_bytes(source_icc)

                src_profile = ImageCms.ImageCmsProfile(str(src_path))
                tgt_profile = ImageCms.ImageCmsProfile(str(tgt_path))

                transform = ImageCms.buildTransform(
                    src_profile, tgt_profile, "RGB", "RGB",
                    renderingIntent=0  # Perceptual
                )

                # Workaround: Pillow's ImageCms only accepts 8-bit RGB images,
                # so 16-bit input is quantized to 8-bit for the transform. The result
                # is then restored to uint16, but the effective precision is limited
                # to 8 bits. This is a known limitation of the Pillow/LittleCMS path.
                logger.warning("Matrix mode uses 8-bit internal precision via LittleCMS; "
                               "16-bit values are quantized during the color transform")
                temp_8bit = (img_array.astype(np.float32) / 257.0).astype(np.uint8)
                pil_img = Image.fromarray(temp_8bit, mode='RGB')

                result = ImageCms.applyTransform(pil_img, transform)

                # Back to float 0-1 range
                result_float = np.array(result).astype(np.float32) / 255.0
                lcms_success = True

                logger.debug(" >LittleCMS: matrix + curve applied")

            except Exception as e:
                logger.warning(f"LittleCMS failed: {e}")

        # Apply manual TRC only if LittleCMS failed
        if lcms_success and result_float is not None:
            # LittleCMS already did everything (matrix + curve), just convert to 16-bit
            logger.debug(" >Using LittleCMS result (no manual curve)")
            result_array = (result_float * 65535.0).astype(np.uint16)
        else:
            # Fallback: apply TRC curve manually (assumes same primaries or already converted)
            logger.debug(" >Applying TRC manually as fallback")
            pixels = img_array.astype(np.float32) / 65535.0

            if curve_type == 'gamma':
                gamma = curve_data
                if gamma > 0 and abs(gamma - 1.0) > 0.001:
                    pixels = np.power(pixels, 1.0 / gamma)
                    logger.debug(f" >Applied gamma {gamma} TRC")
            elif curve_type == 'lut':
                lut = np.array(curve_data)
                for c in range(3):
                    channel = pixels[:,:,c]
                    indices = (channel * (len(lut)-1)).astype(np.int32)
                    indices = np.clip(indices, 0, len(lut)-2)
                    frac = (channel * (len(lut)-1)) - indices
                    pixels[:,:,c] = lut[indices] + frac * (lut[indices+1] - lut[indices])
                logger.debug(" >Applied LUT TRC")

            result_array = (pixels * 65535.0).astype(np.uint16)

        return result_array

    except Exception as e:
        import traceback
        logger.debug(traceback.format_exc())
        raise RuntimeError(f"--matrix: the colour transform failed: {e}") from e

# ═══════════════════════════════════════════════════════════════════════════════
# TIFF OUTPUT
# ═══════════════════════════════════════════════════════════════════════════════

# tifffile validates `subfiletype=` against its own enum, which accepts only
# 0/1/2 and rejects 4 outright ("invalid SubfileType MASK"). Film scanners tag
# the IR/transparency page 4, so reproducing it needs the raw TIFF tag.
_SUBFILETYPE_TAG = 254
_SUBFILETYPE_ACCEPTED = frozenset({1, 2})


def _page_subfiletype_kwargs(value) -> dict:
    """TiffWriter.write() kwargs reproducing SubfileType `value` exactly.

    {} for 0 (the default — no tag needed), the documented parameter for the
    values tifffile accepts, and a raw extratag for the rest. The old code
    mapped everything it could not pass to 2 (PAGE), which silently demoted a
    scanner's IR/mask page to an ordinary extra page on every round trip.
    """
    value = int(value or 0)
    if value == 0:
        return {}
    if value in _SUBFILETYPE_ACCEPTED:
        return {"subfiletype": value}
    # (tag, dtype LONG, count, value, writeonce)
    return {"extratags": [(_SUBFILETYPE_TAG, 4, 1, value, True)]}


# Outputs whose exiftool write failed on an error exiftool itself calls minor
# (this run), and the ones written past such an error with -m.
_minor_metadata_failures = set()
_minor_metadata_unchecked = set()


def _minor_name(tiff_path) -> str:
    """The TIFF's own name, without the staging/temp prefix and suffix."""
    name = re.sub(r"^(?:[0-9a-f]{32}_)+", "", Path(tiff_path).name)
    return re.sub(r"(?:\.tmp)+$", "", name)


def _tiff_rewritable_after_copy(src, tmp_dir) -> bool:
    """Would ExifTool write AGAIN to a TIFF that got `src`'s EXIF? Asked of a
    1x1 TIFF in tmp_dir, never of the decoded one (v2.31.0). Maker notes
    ExifTool cannot parse are copied with a "[minor]" warning, and then no
    later write to that TIFF works without -m ("Maker notes could not be
    parsed"): until v2.30.x the decoder's next write failed there and the
    file was an error with the --exiftool-ignore-minor hint. With one rewrite
    there is no next write, so this asks what it would have said. Either
    command failing is "cannot tell", never "rewritable": a stub that did not
    get the EXIF proves nothing about it."""
    stub = Path(tmp_dir) / "minor_probe.tif"
    try:
        tifffile.imwrite(str(stub), np.zeros((1, 1), np.uint8), software="", metadata=None)
        res = _exiftool_commands(
            [["-overwrite_original", "-tagsfromfile", str(src), "-exif:all#", str(stub)],
             ["-overwrite_original", "-XMP-dc:Identifier=jxlphoto-probe", str(stub)]],
            EXIFTOOL_TIMEOUT, stop_at_failure=False)
        return len(res) == 2 and all(r.returncode == 0 for r in res)
    except Exception:
        return False
    finally:
        try:
            stub.unlink()
        except OSError:
            pass


def _relation_tokens(r) -> list:
    """The dc:Relation items of exiftool's `-j -XMP-dc:Relation` answer; []
    when there is none or the answer cannot be read."""
    if getattr(r, "returncode", 1) != 0 or not getattr(r, "stdout", ""):
        return []
    try:
        import json as _json
        rel = _json.loads(r.stdout)[0].get("Relation")
    except Exception:
        return []
    if rel is None:
        return []
    return [str(v).strip() for v in (rel if isinstance(rel, list) else [rel])]


def _note_minor_metadata(r, tiff_path, paths=()) -> None:
    """Look at one exiftool write on a decoded TIFF (EXIFTOOL_IGNORE_MINOR):
    a failure exiftool calls "[minor]" is remembered for the end-of-run hint;
    with -m on, a write that went past unparseable maker notes is logged once
    per file, because that block reached the TIFF unchecked. Judged without
    the TIFF's path and `paths` (A-1: a folder named "[minor] scans")."""
    text = _without_paths(f"{getattr(r, 'stderr', '') or ''}\n{getattr(r, 'stdout', '') or ''}",
                          tiff_path, *paths)
    name = _minor_name(tiff_path)
    if r.returncode != 0:
        if "[minor]" in text:
            _minor_metadata_failures.add(name)
    elif (EXIFTOOL_IGNORE_MINOR
          and re.search(r"maker ?notes?", text, re.IGNORECASE)   # A-118: "MakerNoteUnknown"
          and name not in _minor_metadata_unchecked):
        _minor_metadata_unchecked.add(name)
        logger.warning(f"  METADATA WRITTEN UNCHECKED (-m) | {name} | exiftool could not "
                       f"parse the maker notes and carried them over as they are")


def copy_metadata(jxl_path, tiff_path, tmp_dir,
                  provenance_sources=None, pixel_sum=None, reduced=None,
                  raw_exif=False, maker_note=False, plain_note=False):
    """Copy metadata from JXL to TIFF using exiftool.

    provenance_sources: every JXL of the group, in page order. Recorded on
    the output so a LATER run can tell whether an existing TIFF came from
    these files — see _provenance_ok.

    pixel_sum: _pixel_sum of the pages written, recorded beside the
    provenance marker (PIXSUM_PREFIX) so a later run can tell this decode
    from the same TIFF retouched since — see _decoded_tiff_edited.

    reduced: the REDUCED_CODES of a decode that is not a full copy of the
    JXL, each written as a REDUCED_PREFIX token with the provenance marker
    (A-003): a later --delete-skipped keeps the JXL behind such a TIFF.

    raw_exif: page 0's EXIF block is already in the TIFF, as stored (round
    119, _patch_tiff_pages): no EXIF copy here -- only the maker note when
    `maker_note` (`-MakerNotes`, which moves it with its offsets) and the
    orientation reset of a turned codestream; False (a direct call, or a
    block that could not be read raw) = the EXIF copied tag by tag, as
    before.

    plain_note: page 0's maker note is plain bytes (round 129): it goes into
    the TIFF after this function's write (_patch_plain_notes, read back
    there), so what ExifTool says of it in the JXL ("[minor]") is neither a
    failure nor something written unchecked.

    Returns False when the metadata COPY failed. exiftool answers a corrupt
    tag or a failed write with a non-zero exit code, not an exception, so
    unchecked calls used to drop the metadata silently: the TIFF passed the
    pixel integrity gate anyway, and --delete-source then removed the JXL
    holding the only copy of that metadata. The caller must treat False as a
    per-file failure (the pixels are fine — the TIFF stays — but the delete
    gate fails closed on it). The same verdict applies to a failed
    PROVENANCE MARKER write: without the marker a later run reads the output
    as an original master and refuses it, so it must not pass as ok either.
    """
    try:
        # Copy all metadata from JXL. Writes on large TIFFs can take a while
        # on slow disks — use generous timeouts (was 10s, which silently
        # dropped metadata on big files).
        # A '%' in the JXL's name would be expanded by -tagsfromfile and
        # the TIFF would get no metadata at all (#550).
        _src = _exiftool_source(jxl_path, tmp_dir)
        # ONE rewrite of the TIFF (v2.31.0). ExifTool rewrites the WHOLE TIFF
        # for every command that writes (241 MB and 0.7 s for a 45 MP page);
        # until v2.30.x a decode wrote it four times: the EXIF copy, the XMP
        # block with the IPTC, the dc:Relation clear and the additions. They
        # could not share a command because a command that writes the XMP as a
        # BLOCK ignores every XMP field it also edits. So the block goes into a
        # small file of its own first, the XMP edits are made THERE (the same
        # ExifTool XMP writer that edited it inside the TIFF: what it cannot
        # name it keeps), and the TIFF gets the EXIF, the edited block and the
        # IPTC in one command. The XMP stays a BLOCK, not a field-by-field copy
        # (-xmp:all): that copy carries only what exiftool can WRITE and
        # dropped a namespace it can merely read — SilverFast's IR/iSRD
        # settings, without which the decoded scan is not recognised as having
        # an IR channel.
        #
        # 1. Reads, nothing written to the TIFF: the block, by ExifTool itself
        #    byte for byte (a '%' path: _xmp_block_args has read it into a file
        #    already, #550), and the JXL's dc:Relation (the block's own).
        _block_lines = _xmp_block_args(jxl_path, tmp_dir)
        block = None
        # A '%' in the temp folder: ExifTool expands it in the file names of
        # -o and <= (the block's own file), so the block goes straight from
        # the JXL into the TIFF and the edits take a second rewrite, as up to
        # v2.30.x (with a plain-named JXL that always worked; review S1). A
        # run refuses such a folder at its start (_percent_temp_problem): this
        # stays for a direct call.
        direct_block = []
        reads = []
        if _block_lines[:1] == ["-tagsfromfile"] and "%" in str(tmp_dir):
            direct_block = [str(a) for a in _block_lines]
        elif _block_lines[:1] == ["-tagsfromfile"]:
            block = Path(tmp_dir) / "metadata_block.xmp"      # never the source's name (#550)
            try:
                block.unlink()
            except OSError:
                pass
            reads.append(["-o", str(block)] + [str(a) for a in _block_lines])
        elif _block_lines:
            block = Path(str(_block_lines[0])[len("-XMP<="):])
        # StructFormat=JSONQ: every value quoted, as the text it is (A-040).
        reads.append(["-j", "-XMP-dc:Relation", "-api", "StructFormat=JSONQ", str(jxl_path)])
        res = _exiftool_commands(reads, EXIFTOOL_TIMEOUT, stop_at_failure=False)
        rr = res[-1]
        copied = True
        if reads[0][:1] == ["-o"]:
            r_block = res[0]
            _said = (r_block.stderr or "") + (r_block.stdout or "")
            # The paths out before the phrase is looked for (A-1).
            if (r_block.returncode != 0
                    and "Nothing to write" not in _without_paths(_said, jxl_path, block)):
                copied = False
                logger.error(f"  METADATA COPY FAILED (exiftool rc={r_block.returncode}, the "
                             f"XMP block) | {tiff_path.name} | {_stderr_tail(_said)}")
            if not block.is_file():
                block = None            # the JXL has no XMP: nothing to keep as a block

        # Strip the internal multi-page marker from dc:Relation but keep any
        # Relation values the user had. We rewrite the bag with only the
        # non-marker items (or clear it if the marker was the only value).
        # Read via exiftool JSON so list items are parsed exactly — splitting
        # on commas/semicolons would corrupt legitimate user values
        # (e.g. "Smith, John").
        try:
            kept = []
            # #582: a read that fails cannot tell which internal markers were
            # copied from the JXL, so they would stay in the TIFF.
            _relation_read_ok = rr.returncode == 0 and bool(rr.stdout)
            if rr.returncode == 0 and rr.stdout:
                try:
                    # A-040: values as the text exiftool printed ("1.50"
                    # stays "1.50", "True" stays "True": StructFormat=JSONQ
                    # in the read): they are written back into the TIFF.
                    _data = _common._json_text(rr.stdout)
                    _rel = _data[0].get("Relation") if _data else None
                except Exception:
                    _rel = None
                    _relation_read_ok = False
                if _rel is not None:
                    _values = [_common._json_word(v) for v in
                               (_rel if isinstance(_rel, list) else [_rel])]
                    def _is_internal_marker(token: str) -> bool:
                        t = token.strip()
                        return (
                            t.startswith(MULTIPAGE_MARKER_PREFIX)
                            or t.startswith(SUBFILETYPE_PREFIX)
                            or t.startswith(DEPTH_FLAG)
                            or t.startswith(PAGE_PREFIX)
                            or t.startswith(PAGES_PREFIX)
                            # Provenance markers the ENCODER writes so a later
                            # run can tell which source made an output. They
                            # describe the JXL, not the picture, and must not
                            # ride along into the reconstructed TIFF.
                            or t.startswith(SRC_PREFIX)
                            or t.startswith(SRCSUM_PREFIX)
                            or t.startswith(_common.STAMPED_PREFIX)
                            or t.startswith(_common.ONLY_PREFIX)
                            or t.startswith(_common.WAS_PREFIX)
                            # Round 115: the JXL's integrity record names its
                            # codestream, never a TIFF (nor a master encoded
                            # from it, which gets its own).
                            or t.startswith(CODESUM_PREFIX)
                            # Round 123: the mark of the JXL's tag box names
                            # that box; the TIFF holds the tags themselves.
                            or t.startswith(TAGBOX_PREFIX)
                            # A derivative's recipe marker describes THAT
                            # file; the TIFF (and any master encoded from it)
                            # is not a derivative (E8/D4, 2026-10-08 audit).
                            or t.startswith(DERIVED_XMP_PREFIX)
                            # Facts about the JXL's channels / about the TIFF
                            # an earlier decode wrote: never carried into a
                            # NEW TIFF (the pixel sum is re-written fresh).
                            or t.startswith(EXTRASAMPLES_PREFIX)
                            or t.startswith(PIXSUM_PREFIX)
                            or t.startswith(REDUCED_PREFIX)
                            # Written back as real tags on the page.
                            or t.startswith(TIFFTAG_PREFIX)
                            # Written back as a rebuilt page (A-026).
                            or t.startswith(DROPPEDPAGE_PREFIX)
                            or t.startswith(SCAN_PREFIX)
                            # Round 123 (U-16): a PNG's chunks, for a PNG
                            # export only.
                            or t.startswith(_common.PNGCHUNK_PREFIX)
                            or t.startswith(_common.PNGCHUNKS_PREFIX)
                            # The JXL's copy of the original ICC: the TIFF
                            # has its real ICC tag (kept with --no-icc-cleanup,
                            # like the old CreatorTool marker).
                            or (CLEANUP_XMP_ICC_MARKER
                                and t.startswith(ICC_PROFILE_PREFIX))
                            or t == ICC_INHERITED_FLAG
                            or t == _common.EXIF_INHERITED_FLAG
                            # Round 126: what the JXL left out of ITS source;
                            # the TIFF is a decode of the JXL, not that source.
                            or t.startswith(_common.LEFTOUT_PREFIX)
                            or t == GRAYSCALE_FLAG
                            or t == THUMB_FLAG
                        )
                    kept = [str(v).strip() for v in _values
                            if str(v).strip() and not _is_internal_marker(str(v))]
                    has_internal = len(kept) != len([v for v in _values if str(v).strip()])
                else:
                    has_internal = False
            else:
                has_internal = False
            # The clear and the additions as ONE set of lines: `X=` then `X+=v`
            # in one exiftool command do NOT sequence as clear-then-append for
            # a list tag — any `+=` keeps what the file holds — so the lines are
            # collapsed into all-`=` assignments, which replace the list
            # (_collapse_list_reset, the encoder's and the recompressor's rule).
            # The stale internal markers copied from the JXL must not survive
            # (test_decoder_markers_do_not_leak_into_the_tiff).
            if not _relation_read_ok:
                # Same verdict as any other failed metadata step (#582): the
                # TIFF may carry the JXL's internal tokens next to its own.
                copied = False
                # ERROR, like every other failed copy step (rc8, Fable's C6:
                # the file's only ERROR line said "see above", and a serve
                # answer, which carries ERROR lines, had no cause).
                logger.error(
                    f"  RELATION READ FAILED (exiftool rc={rr.returncode}) | "
                    f"{tiff_path.name} — the JXL's internal markers may stay in the TIFF")
            edit = []
            if has_internal:
                edit.append("-XMP-dc:Relation=")
                edit += [f"-XMP-dc:Relation+={_argfile_safe(v)}" for v in kept]
            if provenance_sources:
                # Record WHICH JXLs made this TIFF, so a later run can tell
                # whether an existing output belongs to the source about to
                # replace it (see _provenance_ok).
                edit += _provenance_marker_args(list(provenance_sources))
                if pixel_sum:
                    edit.append("-XMP-dc:Relation+=" + PIXSUM_PREFIX + pixel_sum)
                # A-003: a reduced decode says what it is (one token per
                # reason), in the same edits as the marker it qualifies.
                edit += [f"-XMP-dc:Relation+={REDUCED_PREFIX}{c}" for c in (reduced or ())]
            # Which toolkit version wrote this TIFF (write-only; see
            # _history_args). With the other XMP edits — no extra command.
            edit += _history_args("converted", jxl_path, tiff_path, codec="djxl")
            # #623/#634: a codestream orientation is already applied to the
            # decoded pixels: the copied EXIF Orientation is reset to 1 (in the
            # TIFF's command) and its XMP mirror removed (with the XMP edits).
            # A-036: ExifImageWidth/Height follow the upright pixels; a TIFF
            # has no IFD1 thumbnail to clear (its IFD1 is the next page).
            _orient = [a for a in _orientation_reset_args(jxl_path)
                       if a != _common._IFD1_CLEAR]
            edit += [a for a in _orient if a.startswith("-XMP")]
            edit = _collapse_list_reset(edit)

            # 2. The XMP edits on the block's own file, then the TIFF's ONE
            #    rewrite (the EXIF with its VALUES, #684; the edited block; the
            #    IPTC), then the two reads the rare clean-ups below decide from.
            #    Each command keeps its own verdict and a failed one never stops
            #    the next (stop_at_failure=False), as when each was a call of
            #    its own.
            cmds = []
            if raw_exif:
                # Round 119: nothing of the EXIF but the maker note and the
                # orientation reset; NoMandatory: ExifTool adds none of the
                # tags it calls mandatory (it does not persist between the
                # commands of a kept-open ExifTool, round 118's N-5).
                _restored = []
                write = (_raw_exif_write_args(_src, jxl_path, maker_note)
                         or ["-overwrite_original", "-api", "NoMandatory=1"])
            else:
                _restored = _restored_tag_names(jxl_path, tiff_path)       # #698
                write = (["-overwrite_original", "-tagsfromfile", _src, "-exif:all#"]
                         # A-031: exiftool's unsafe tags arrive only by name.
                         + [f"-{t}#" for t in _EXIF_UNSAFE_TIFF_TAGS]
                         + _restored_tag_exclusions(_restored)
                         + [a for a in _orient if not a.startswith("-XMP")])
            i_edit = None
            if block is not None:
                i_edit = len(cmds)
                cmds.append(["-overwrite_original"] + edit + [str(block)])
                write.append(f"-XMP<={block}")
            write += direct_block
            write += ["-tagsfromfile", _src, "-iptc:all"]
            if block is None and not direct_block:
                write += edit           # no block to keep: the edits go into the TIFF's XMP
            write.append(str(tiff_path))
            i_write = len(cmds)
            cmds.append(write)
            _exif_back = _restored_tag_exif_copy(_restored, _src, tiff_path)
            i_exif_back = None
            if _exif_back is not None:
                i_exif_back = len(cmds)
                cmds.append(_exif_back)
            if direct_block:
                # A command that writes the block ignores the XMP edits it
                # also makes: they follow in a command of their own.
                i_edit = len(cmds)
                cmds.append(["-overwrite_original"] + edit + [str(tiff_path)])
            # No clean-up of Software or ImageDescription (round 119, U-21):
            # every page this decoder writes goes out without tifffile's
            # default ones (metadata=None, software=''), so a value there is
            # the JXL's -- "tifffile" in a program's name, a caption that
            # starts like tifffile's JSON -- and stays.
            # Read back: the marker proves the edited XMP arrived, whatever
            # ExifTool printed (Fable's review, M1).
            cmds += [["-j", "-XMP-dc:Relation", str(tiff_path)]]
            res2 = _exiftool_commands(cmds, EXIFTOOL_TIMEOUT, stop_at_failure=False)
            r_write = res2[i_write]
            # What ExifTool said, without the command's paths (A-1: a folder
            # named "[minor] scans" was the maker notes' word).
            _cmd_paths = (jxl_path, block, _src)
            if not plain_note:
                _note_minor_metadata(r_write, tiff_path, _cmd_paths)
            if i_exif_back is not None and res2[i_exif_back].returncode != 0:
                logger.warning(f"  >EXIF tags sharing a name with the restored private "
                               f"tags were not copied ({_restored}) | {tiff_path.name} | "
                               f"{_stderr_tail(res2[i_exif_back].stderr)}")
            _said = _without_paths(f"{r_write.stderr or ''}\n{r_write.stdout or ''}",
                                   tiff_path, *_cmd_paths)
            if r_write.returncode != 0:
                copied = False
                logger.error(f"  METADATA COPY FAILED (exiftool rc={r_write.returncode}) | "
                             f"{tiff_path.name} | {_stderr_tail(r_write.stderr)}")
            elif ("[minor]" in _said and not EXIFTOOL_IGNORE_MINOR
                  and not plain_note
                  and not _tiff_rewritable_after_copy(_src, tmp_dir)):
                # Maker notes ExifTool cannot parse: the copy only warns, but the
                # TIFF can no longer be written without -m — the file is an
                # error with the --exiftool-ignore-minor hint, as before v2.31.0
                # (EXIFTOOL_IGNORE_MINOR is the opt-in that carries them over).
                copied = False
                _minor_metadata_failures.add(_minor_name(tiff_path))
                logger.error(f"  METADATA COPY FAILED (exiftool calls the maker notes "
                             f"minor and cannot write past them) | {tiff_path.name} | "
                             f"{_stderr_tail(r_write.stderr)}")
            if direct_block:
                _note_minor_metadata(res2[i_edit], tiff_path, _cmd_paths)   # the TIFF's second write
            if i_edit is not None and res2[i_edit].returncode != 0:
                # The provenance marker is what a LATER run uses to tell this
                # output from an original master (_provenance_ok, and
                # _decode_output_is_ours for the smart-sync skip). A TIFF
                # written without it is refused on the next run — and this run
                # would have reported "ok" while the delete gate removed the JXL
                # holding the only other copy of this metadata. Not a silent
                # skip: warn and fail the file, like a failed copy.
                r_edit = res2[i_edit]
                copied = False
                logger.error(
                    f"  PROVENANCE MARKER WRITE FAILED (exiftool rc={r_edit.returncode}) | "
                    f"{tiff_path.name} | "
                    f"{_stderr_tail(r_edit.stderr or r_edit.stdout or 'no output')} — "
                    f"a later run will treat this TIFF as an original master"
                    + (" (and the JXL's internal markers may stay in it)"
                       if has_internal else ""))
            # The marker read back. ExifTool answers a -XMP<= file it cannot
            # open with "Error opening file" and exit status 0 (an antivirus
            # or an indexer holding the block's file for an instant): the TIFF
            # then had the EXIF only — no XMP, no jxlphoto-src, no History —
            # and the copy said OK, and --delete-source removed the JXL that
            # held the only copy (Fable's review, M1). This run's own marker
            # must be in the TIFF now.
            if copied and provenance_sources:
                want = SRC_PREFIX + _source_path_id(list(provenance_sources)[0])
                if want not in _relation_tokens(res2[-1]):
                    copied = False
                    logger.error(
                        f"  METADATA COPY FAILED (the provenance marker is not in the TIFF "
                        f"after the write: its XMP did not arrive) | {tiff_path.name} | "
                        f"{_stderr_tail(r_write.stderr)}")

        except Exception as e_rel:
            # Same verdict as a non-zero rc above: the block either wrote the
            # provenance marker or it did not. An exception here used to be
            # logged at DEBUG and the metadata copy still reported success —
            # the TIFF left without its marker and was read as a master on
            # the next run. "Skipped" must never read as ok.
            logger.warning(f"Relation/provenance marker write FAILED: {e_rel}")
            copied = False
        return copied
    except Exception as e:
        # A raised failure mid-copy means the metadata is partial at best —
        # the same fail-closed verdict as a non-zero exiftool exit.
        logger.error(f"Metadata copy FAILED: {e}")
        return False

def _raw_exif_write_args(src, jxl_path, maker_note) -> list:
    """The ExifTool arguments (without the TIFF) that finish page 0's EXIF
    once its block is in the TIFF as stored (round 119): its maker note
    copied by ExifTool when `maker_note` (`-MakerNotes` from `src`, which
    moves it and corrects its offsets) and the orientation reset of a turned
    codestream (#623, A-036; its XMP part rides with the XMP edits), under
    NoMandatory. [] when there is nothing to do."""
    orient = [a for a in _orientation_reset_args(jxl_path)
              if a != _common._IFD1_CLEAR and not a.startswith("-XMP")]
    copy = (["-MakerNotes"] if maker_note else []) + [a for a in orient if "<" in a]
    sets = [a for a in orient if "<" not in a]
    if not copy and not sets:
        return []
    out = ["-overwrite_original", "-api", "NoMandatory=1"]
    if copy:
        # Never a bare -tagsfromfile: without a tag after it, it copies all.
        out += ["-tagsfromfile", str(src)] + copy
    return out + sets


def cleanup_xmp_icc(tiff_path):
    """Remove the ICC:base64 marker from XMP CreatorTool (JXLs written up to
    v2.18.x). The jxlphoto-iccprofile token of newer ones leaves with the
    other internal dc:Relation markers (_is_internal_marker)."""
    if not CLEANUP_XMP_ICC_MARKER:
        return
    try:
        r = _run_exiftool_argfile(
            ["-s", "-s", "-s", "-XMP-xmp:CreatorTool", str(tiff_path)], timeout=EXIFTOOL_TIMEOUT
        )
        if r.returncode == 0 and r.stdout and "ICC:" in r.stdout:
            content = r.stdout.strip()
            # Blob is bounded: base64 chars only up to the next pipe or EOL,
            # so a trailing " | Real App" segment is never eaten.
            clean = re.sub(r'ICC:[A-Za-z0-9+/=]+(?=\s*(\||$))', '', content, flags=re.MULTILINE).strip()
            if 'ICC:' in clean and '|' not in content:
                # No pipe separators: the lookahead could not fire, but a
                # long base64 blob is unambiguous (real words are never
                # 64+ base64 chars).
                clean = re.sub(r'ICC:[A-Za-z0-9+/=]{64,}', '', clean).strip()
            clean = re.sub(r'\s*\|\s*$', '', clean)   # trailing pipe
            clean = re.sub(r'^\s*\|\s*', '', clean)   # leading pipe (ICC was mid-string)
            # A-107: nothing but the ICC (a master of v2.18 or older whose
            # photo had no CreatorTool): the tag goes — CreatorTool names the
            # program that made the photo, and this decoder did not.
            _run_exiftool_argfile(
                ["-overwrite_original",
                 f"-XMP-xmp:CreatorTool={_argfile_safe(clean)}", str(tiff_path)], timeout=EXIFTOOL_TIMEOUT
            )
            logger.debug(" >Cleaned up XMP CreatorTool")
    except Exception as e:
        logger.debug(f"XMP cleanup skipped: {e}")

# Rows converted to 8 bits at a time for the preview (#570).
_PREVIEW_BLOCK_ROWS = 256
# The preview's 16 -> 8 bits as a table of every 16-bit value: the byte
# np.rint(v / 257) gives for each, without the float division over the page
# (0.43 -> 0.24 s per 45 MP page, Fable's sweep V3, 2026-11-22).
_U16_TO_U8 = np.rint(np.arange(65536) / 257).astype(np.uint8)


def _reduction_to_srgb(img, icc_data):
    """(image, error or None): the reduced copy of the main image `img` (a
    Pillow image of 8 bits) converted from the main image's profile
    `icc_data` to sRGB — the numbers a page WITHOUT a profile of its own must
    hold — for the decoder's JPEG preview page and the rebuilt thumbnail page
    of a Capture One export (the one copy of the conversion, the second
    review of R6, S5, 2.31.1-dev12). Without a profile or without ImageCms
    the image comes back as it is. A GREY image (mode 'L') comes back as it
    is too, without trying (S6): a grey profile cannot be converted to the
    sRGB profile ("cannot build transform"), and a grey page keeps the main
    image's numbers — what both pages always held. Otherwise the conversion,
    or on its failure the image as it is and the exception."""
    if not icc_data or not ImageCms or img.mode == 'L':
        return img, None
    try:
        return ImageCms.profileToProfile(
            img, ImageCms.ImageCmsProfile(io.BytesIO(icc_data)),
            ImageCms.createProfile('sRGB')), None
    except Exception as e:
        return img, e


def _jpeg_preview_array(img_data, icc_data):
    """The preview page of a single-page TIFF: (array, (width, height)) — the
    JPEG_PREVIEW_SIZE px sRGB JPEG (quality 90) decoded back, as tifffile
    stores it with compression='jpeg' — or None for an empty image. Raises on
    any other failure (the caller only warns: a preview is never worth
    failing a decode).

    The decoder writes it as page 1 in the same TiffWriter as the image
    (#681). It used to rebuild the finished file for it — read the TIFF back,
    compress its page again and copy the result over: 2 x 251 MB written and
    read for a 45 MP page. The array is the one that rebuild made (the same
    pixels, the same steps), so the file is the same.

    ICC: the page's own (None for a page whose profile was INHERITED: the
    original carried no tag) converts the preview to sRGB for Windows
    Explorer; the preview page itself carries none.
    """
    if img_data.ndim == 3 and img_data.shape[2] == 4:
        # JPEG preview cannot carry alpha; drop the alpha channel before
        # generating the preview. The main image retains alpha in the TIFF.
        img_data = img_data[:, :, :3]
    elif img_data.ndim == 3 and img_data.shape[2] == 2:
        # Gray+alpha (LA): keep only the gray channel for the preview —
        # Image.save() cannot write mode LA as JPEG. The main image
        # retains the alpha extrasample in the TIFF.
        img_data = img_data[:, :, 0]

    if img_data.ndim == 2:
        h, w = img_data.shape
    else:
        h, w = img_data.shape[:2]

    # Safety check: skip preview for empty/corrupted images
    if h == 0 or w == 0 or img_data.size == 0:
        logger.warning(f" >Skipping JPEG preview: empty image dimensions ({h}x{w})")
        return None

    # Calculate resize dimensions — never UPSCALE a small image for a
    # "preview" (a preview larger than the source is always wrong).
    max_dim = min(JPEG_PREVIEW_SIZE, max(w, h))
    if w >= h:
        new_w = max_dim
        new_h = max(1, int(h * max_dim / w))
    else:
        new_h = max_dim
        new_w = max(1, int(w * max_dim / h))

    # Convert to 8-bit for JPEG preview (rounded, like the rest of the
    # pipeline — not a bit-shift truncation). In blocks of rows (#570):
    # the float of the WHOLE image was ~2.2 GB per worker on a 45 MP
    # master (4 GB at 84 MP) for a 256 px preview. Same formula per
    # block, so the preview is byte-identical.
    if img_data.dtype == np.uint8:
        img_8bit = img_data
    else:
        img_8bit = np.empty(img_data.shape, dtype=np.uint8)
        if img_data.dtype == np.uint16:
            def _to8(block):
                return _U16_TO_U8[block]
        else:
            mx = img_data.max()
            # Handle NaN, Inf, or zero max values safely
            if np.isnan(mx) or np.isinf(mx) or mx <= 0:
                logger.warning(f" >Invalid max value ({mx}) for 8-bit conversion, using direct cast")

                def _to8(block):
                    return np.clip(block, 0, 255).astype(np.uint8)
            else:
                def _to8(block):
                    return ((block.astype(np.float32) / mx) * 255).astype(np.uint8)
        for _y in range(0, img_data.shape[0], _PREVIEW_BLOCK_ROWS):
            img_8bit[_y:_y + _PREVIEW_BLOCK_ROWS] = _to8(
                img_data[_y:_y + _PREVIEW_BLOCK_ROWS])

    # Resize using high-quality resampling
    pil_img = Image.fromarray(img_8bit)
    try:
        resample = Image.Resampling.LANCZOS   # Pillow >= 9.1
    except AttributeError:
        resample = Image.LANCZOS              # Pillow < 9.1
    preview = pil_img.resize((new_w, new_h), resample)

    # Convert preview to sRGB for Windows Explorer compatibility
    # (similar to Capture One behavior). A grey preview keeps its values
    # (_reduction_to_srgb).
    _converted, _err = _reduction_to_srgb(preview, icc_data)
    if _err is not None:
        logger.debug(f" >Preview color conversion failed: {_err}, using original")
    elif _converted is not preview:
        logger.debug(" >Preview converted to sRGB")
    preview = _converted

    # The JPEG WITHOUT an ICC (sRGB assumed by Windows), decoded back: the
    # page tifffile writes with compression='jpeg'. In memory — the same
    # encoder output the temp file of the rebuild held.
    buf = io.BytesIO()
    preview.save(buf, format='JPEG', quality=90)
    buf.seek(0)
    with Image.open(buf) as jpeg_preview:
        jpeg_arr = np.array(jpeg_preview)
    return jpeg_arr, (new_w, new_h)


def _preview_page_kwargs(jpeg_arr) -> dict:
    """tifffile arguments of the preview page: a reduced-resolution image
    (NewSubfileType 1, as Capture One writes it), JPEG-compressed, no ICC
    (Windows Explorer uses page 0's)."""
    grey = jpeg_arr.ndim == 2 or (jpeg_arr.ndim == 3 and jpeg_arr.shape[2] == 1)
    return {
        'photometric': 'MINISBLACK' if grey else 'RGB',
        'compression': 'jpeg',
        'subfiletype': 1,  # Marks as thumbnail/reduced resolution
        # Without tifffile's default Software and shaped-JSON ImageDescription
        # (#681): copy_metadata runs no clean-up of this page (#682). Keep it
        # so: ExifTool rewrites the whole TIFF for any command, even one that
        # finds nothing to change.
        'metadata': None,
        'software': '',
    }


def _thumbnail_from_main(pixels, width, height, grey, depth, icc_data=None):
    """A page of width x height rebuilt from the main image `pixels` (A-026):
    its colour channels (grey: the first one), to 8 bits with the preview's
    table (_U16_TO_U8, in blocks of rows), resized with the preview's LANCZOS,
    then back to 16 bits (x 257) when `depth` is 16. No profile of its own.

    `icc_data`: the main image's profile. The page has no ICC tag, so its
    numbers must be what a page without one means — sRGB — exactly like the
    decoder's own preview page (_jpeg_preview_array), which this page stands
    in for in a Capture One decode. Capture One's own thumbnail page is sRGB
    too (measured on the real exports, review of R6: the ProPhoto main image's
    numbers, untagged, came out visibly flat — per-pixel saturation 30 against
    the original thumbnail's 45 and the sRGB conversion's 45). Without a
    profile, without ImageCms or when the conversion fails, the numbers stay
    the main image's (a WARNING for a failure; never a failed decode). A
    grey page keeps them too, with no WARNING: a colour page is converted
    to sRGB, a grey one keeps its values (_reduction_to_srgb, 2.31.1-dev12)."""
    img = pixels
    if img.ndim == 3:
        img = img[:, :, 0] if grey else img[:, :, :3]
    if img.dtype == np.uint16:
        img8 = np.empty(img.shape, dtype=np.uint8)
        for _y in range(0, img.shape[0], _PREVIEW_BLOCK_ROWS):
            img8[_y:_y + _PREVIEW_BLOCK_ROWS] = _U16_TO_U8[img[_y:_y + _PREVIEW_BLOCK_ROWS]]
    else:
        img8 = np.ascontiguousarray(img, dtype=np.uint8)
    try:
        resample = Image.Resampling.LANCZOS   # Pillow >= 9.1
    except AttributeError:
        resample = Image.LANCZOS              # Pillow < 9.1
    small = Image.fromarray(img8).resize((int(width), int(height)), resample)
    small, _err = _reduction_to_srgb(small, icc_data)
    if _err is not None:
        logger.warning(f" >The rebuilt thumbnail page keeps the main image's colour "
                       f"numbers (its conversion to sRGB failed: {_err})")
    arr = np.array(small)
    if depth == 16:
        arr = arr.astype(np.uint16) * 257
    return arr


def _rebuild_dropped_pages(page_arrays, page_entries, main_name) -> list:
    """The page_arrays entries of the thumbnail pages the encoder left out of
    this group's TIFF (DROPPEDPAGE_PREFIX, A-026, the owner's decision #17):
    each rebuilt from the main image (the first page that is not a
    thumbnail) at the size, colour samples and SubfileType its record names,
    the depth the policy gives a thumbnail of that depth, no profile of its
    own (written like an archived thumbnail with jxlphoto-icc:inherited) and
    its colours converted to sRGB from the main image's profile, like the
    decoder's own preview (_thumbnail_from_main), at
    its index. It is not the original's page — nothing of it was kept — and
    nothing compares it. A record the main image cannot serve (no main page,
    grey against colour, a page larger than the main image) is left out, and one whose index is taken or comes
    before the main page goes right after it — each with a WARNING, never an
    error. --thumbnail-handling ignore rebuilds none."""
    recs = []
    for e in page_entries:
        recs += _dropped_pages_by_jxl.get(os.path.normcase(str(e[0])), [])
    if not recs or str(THUMBNAIL_HANDLING).lower() == "ignore":
        return []
    main = next((a for a in page_arrays if not a[2]), None)
    used = {a[1] for a in page_arrays}
    out, after = [], 0
    for idx, w, h, bits, spp, sft in sorted(set(recs)):
        what = f"the original's thumbnail page {idx} ({w}x{h})"
        if main is None:
            logger.warning(f" >{what} is not rebuilt: the group has no main page | {main_name}")
            continue
        px = main[0]
        main_grey = px.ndim == 2 or (px.ndim == 3 and px.shape[2] in (1, 2))
        grey = spp in (1, 2)
        if main_grey != grey:
            logger.warning(f" >{what} is not rebuilt: its {spp} sample(s) do not match the "
                           f"main image | {main_name}")
            continue
        if w * h > px.shape[0] * px.shape[1]:
            # A record no thumbnail page gives (a damaged or hand-made token):
            # an image "reduced" to more pixels than the main one — never a
            # resize of any size the token names (it failed the whole group).
            logger.warning(f" >{what} is not rebuilt: it is larger than the main image "
                           f"| {main_name}")
            continue
        pos = idx
        if idx <= main[1] or idx in used:
            after += 1
            pos = main[1] + after / 100.0
            logger.warning(f" >{what} is rebuilt right after the main page (its own place "
                           f"is not free) | {main_name}")
        if DJXL_OUTPUT_DEPTH == 8:
            depth = 8
        elif DEPTH_POLICY == "force16":
            depth = 16
        elif DEPTH_POLICY == "preserve_original":
            depth = bits
        else:  # preserve_thumbnails
            depth = 8 if bits == 8 else 16
        # The profile that describes the main image's numbers (None for a
        # page whose profile was inherited, as the preview does).
        arr = _thumbnail_from_main(px, w, h, grey, depth,
                                   None if main[4] else main[3])
        out.append((arr, pos, True, None, True, sft, grey, depth))
        used.add(pos)
        logger.info(f" >Rebuilt {what} from the main image ({depth}-bit; the encoder left "
                    f"it out of the JXL) | {main_name}")
    return out

# ═══════════════════════════════════════════════════════════════════════════════
# PATH RESOLUTION (ALL MODES 0-8)
# ═══════════════════════════════════════════════════════════════════════════════

def resolve_output(jxl_path: Path, mode: int, input_root: Path,
                   single_file: bool = False) -> Path:
    """Resolve output TIFF path based on mode (0-8)"""

    def _warn_if_outside(result: Path) -> Path:
        # Modes 4/5 can land OUTSIDE the selected input tree for files at its
        # root — surface that instead of surprising the user later.
        #
        # Modes 4/5 also accept a single FILE as the input. The root the
        # caller passes is then the file's own parent folder, and the output
        # is a SIBLING of that folder BY DESIGN — anchoring on the parent
        # flags every legitimate single-file run. The tree such a run must
        # stay inside is the folder holding that sibling pair, one level up
        # (same case the encoder already fixes with input_root.is_file();
        # the decoder's caller passes a folder, so it flags it explicitly).
        anchor = input_root.parent if single_file else input_root
        if result is not None and not _is_relative_to(result, anchor):
            logger.warning(f"Output outside input tree: {jxl_path.name} -> {result}")
        return result

    if mode == 0:
        # Mode 0: Single file in-place or flat directory
        if input_root != jxl_path.parent:
            return input_root / jxl_path.with_suffix(".tif").name
        return jxl_path.parent / jxl_path.with_suffix(".tif").name

    elif mode == 1:
        # Mode 1: Subfolder inside each JXL folder
        return jxl_path.parent / CONVERTED_TIFF_FOLDER / jxl_path.with_suffix(".tif").name

    elif mode == 2:
        # Mode 2: Flat output to specified directory
        return input_root / jxl_path.with_suffix(".tif").name

    elif mode == 3:
        # Mode 3: Subfolder inside each JXL folder (custom name)
        return jxl_path.parent / TIFF_FOLDER_NAME / jxl_path.with_suffix(".tif").name

    elif mode == 4:
        # Mode 4: Rename folder replacing JXL suffix with TIFF suffix
        old_name = jxl_path.parent.name
        new_name = _replace_suffix_token(old_name, JXL_SUFFIX_TO_REPLACE, TIFF_SUFFIX_REPLACE)
        if new_name == old_name:
            new_name = old_name + "_" + TIFF_SUFFIX_REPLACE
            logger.warning(f"'{JXL_SUFFIX_TO_REPLACE}' not found as a token in '{old_name}', using '{new_name}'")
        return _warn_if_outside(jxl_path.parent.parent / new_name / jxl_path.with_suffix(".tif").name)

    elif mode == 5:
        # Mode 5: Sibling folder next to each JXL folder
        return _warn_if_outside(jxl_path.parent.parent / TIFF_FOLDER_NAME / jxl_path.with_suffix(".tif").name)

    elif mode == 6:
        # Mode 6: EXPORT anchor - only JXLs INSIDE export marker folder
        # Match only path *directory* parts (parts[:-1]); a JXL whose own
        # filename happens to start/end with the marker is not an anchor.
        jxl_path = Path(os.path.abspath(jxl_path))          # A-060
        parts = list(jxl_path.parts)
        marker_lower = EXPORT_MARKER.lower()
        # Match folders starting or ending with EXPORT_MARKER case-insensitively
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
        return export_dir / EXPORT_TIFF_FOLDER / rel.with_suffix(".tif")

    elif mode == 7:
        # Mode 7: EXPORT anchor - only JXLs inside export marker/[subfolder]
        jxl_path = Path(os.path.abspath(jxl_path))          # A-060
        parts = list(jxl_path.parts)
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
            if len(rel_parts) > 1:
                rel = Path(*rel_parts[1:])
            else:
                rel = Path(rel_parts[0])

        return export_dir / EXPORT_TIFF_FOLDER / rel.with_suffix(".tif")

    elif mode == 8:
        # Mode 8: In-place recursive - TIFF goes to same folder as JXL
        return jxl_path.parent / jxl_path.with_suffix(".tif").name

    raise ValueError(f"Invalid mode: {mode}")

# ═══════════════════════════════════════════════════════════════════════════════
# MAIN CONVERSION
# ═══════════════════════════════════════════════════════════════════════════════

def _converted_from_linear_srgb(jxl_path, tmp_dir, png_path, orig_icc, original_icc,
                               target_depth):
    """The decode of a lossy JXL that carries its ICC profile as a blob
    (djxl returns such a file in LINEAR sRGB): the float PFM converted to
    the original profile -- the one recorded in XMP (`original_icc`), else
    the JXL's own blob (`orig_icc`, djxl's --orig_icc_out). Alpha comes
    from `png_path`, djxl's integer decode. Returns (pixels, final_icc).
    Moved out of the roundtrip branch for the basic one too (M-2 of round
    124's check: a JXL with no profile in XMP got djxl's linear sRGB, a
    TIFF in another colour space than the photo's)."""
    # Lossy JXL carrying a whole ICC blob (a table-curve profile with
    # no native JXL form): djxl returned LINEAR sRGB, so pasting the
    # original ICC on these pixels would give wrong colours (measured
    # 15.4 dB). The correct decode is the float PFM (which keeps the
    # out-of-sRGB-gamut values) CONVERTED to the original profile
    # (measured 51.9 dB — the native-path figure).
    if shutil.which("magick") is None:
        raise RuntimeError(
            "this JXL stores its ICC profile inside a lossy file; "
            "decoding it correctly needs ImageMagick (magick) on PATH")
    pfm_path = tmp_dir / "decoded.pfm"
    float_icc = tmp_dir / "float_out.icc"
    r = _run_captured(["djxl", str(jxl_path), str(pfm_path),
                       f"--icc_out={float_icc}"], DJXL_TIMEOUT)
    if r.returncode != 0 or not pfm_path.exists():
        err = _stderr_tail(r.stderr)
        raise RuntimeError(f"djxl float decode failed: {err}")
    if original_icc:
        target_path = tmp_dir / "orig_target.icc"
        target_path.write_bytes(original_icc)
        final_icc = original_icc
    else:
        target_path = orig_icc
        final_icc = orig_icc.read_bytes()
    if _icc_a2b_only(final_icc):
        # An input (scanner) profile with A2B tables and no B2A: the
        # way back from linear sRGB falls to its matrix/TRC, which is
        # not the inverse of A2B0 (27 dB on a real scan). The decode
        # is still the best available, but it is NOT a faithful copy
        # of the master — the delete gate keeps the JXL.
        _unfaithful_decodes.add(os.path.normcase(str(jxl_path)))
        _mark_reduced(jxl_path, "a2b")
        logger.warning(
            f" >ICC blob in a lossy file whose profile has no B2A table "
            f"(an input/scanner profile): the colours of this decode are "
            f"an approximation, and the JXL will NOT be deleted | "
            f"{jxl_path.name}")
    conv_png = tmp_dir / "converted.png"
    r = _run_captured(["magick", str(pfm_path),
                       "-profile", str(float_icc),
                       "-intent", "Relative",
                       "-profile", str(target_path),
                       "-depth", "16"] + _TEMP_PNG_ARGS + ["png:" + _magick_out_path(conv_png)],
                      DJXL_TIMEOUT)
    if r.returncode != 0 or not conv_png.exists():
        err = _stderr_tail(r.stderr)
        raise RuntimeError(f"magick ICC conversion failed: {err}")
    rgb, _ = read_png_to_numpy(conv_png, target_depth=target_depth)
    # The PFM has no alpha channel, and alpha is not colour-managed:
    # take it from the integer PNG of the first decode, RGB from the
    # converted float path.
    alpha = None
    if _png_has_alpha(png_path):
        _rgb_i, alpha = read_png_to_numpy(png_path, target_depth=target_depth)
    if alpha is not None:
        pixels = np.dstack([rgb, alpha])
    else:
        pixels = rgb
    logger.info(" >ICC blob in a lossy file: decoded to float and "
                "CONVERTED from djxl's linear sRGB to the original "
                "profile (pasting it would give wrong colours)")
    return pixels, final_icc


def decode_jxl_to_numpy(jxl_path, tmp_dir, target_icc_path=None, target_depth=None):
    """
    Decode a single JXL to a numpy array using the same strategy logic as convert_one.

    Returns (pixels, final_icc_bytes, reason, strategy) where:
      - pixels is a numpy array ready for TIFF writing
      - final_icc_bytes is the ICC profile to embed (may be None)
      - reason is a human-readable decode strategy description
      - strategy is one of 'roundtrip', 'matrix', 'none', 'basic'

    target_depth: 8 or 16. Defaults to the global DJXL_OUTPUT_DEPTH.
    """
    if target_depth is None:
        target_depth = DJXL_OUTPUT_DEPTH

    ppm_path = tmp_dir / "decoded.ppm"
    djxl_icc_path = tmp_dir / "djxl.icc"

    # Extract ICC first to decide strategy
    original_icc, icc_source = get_source_icc(jxl_path, tmp_dir)

    # Analyze ICC to get hint for logging
    if original_icc:
        original_icc_hint = analyze_icc_profile(original_icc)
        logger.debug(f" >ICC extracted from {icc_source} ({original_icc_hint})")

    # Select decode strategy based on ICC presence
    mode, reason = select_decode_strategy(has_original_icc=original_icc is not None)
    logger.debug(f" >{reason}")

    if mode == 'roundtrip':
        png_path = tmp_dir / "decoded_roundtrip.png"
        icc_args, out_icc, orig_icc = _djxl_icc_args(tmp_dir)
        # The pixels from memory (#681); the PNG as before when the PAM cannot
        # carry them, or for a lossy ICC blob, whose float route below takes
        # the alpha channel from that PNG.
        planes = _decode_planes_in_memory(jxl_path, icc_args, target_depth)
        same = _decoded_in_original_space(out_icc, orig_icc) if planes is not None else None
        if planes is None or same is False:
            planes = None
            decode_auto_png(jxl_path, png_path, extra_args=icc_args)
            same = _decoded_in_original_space(out_icc, orig_icc)
        if same is False:
            pixels, final_icc = _converted_from_linear_srgb(
                jxl_path, tmp_dir, png_path, orig_icc, original_icc, target_depth)
            reason = "Roundtrip (converted: lossy ICC blob)"
            return pixels, final_icc, reason, mode
        if same is None:
            # Fail closed (round 43, D-5): djxl did not write EITHER probe
            # profile, so nothing can prove these pixels kept the file's own
            # colour space. Pasting the original ICC here is exactly the
            # linear-sRGB trap on a LOSSY file carrying an ICC blob (measured
            # 15.4 dB wrong), and "is this file lossy?" cannot be answered
            # without the probes — so the paste is refused in every case the
            # probes are missing, which on a supported djxl means the probes
            # were lost, and on an odd one means the whole check is absent.
            raise RuntimeError(
                "djxl did not write the --icc_out/--orig_icc_out profiles this "
                "decode needs to prove the pixels kept the file's own colour "
                "space; the original ICC must NOT be pasted without that proof "
                "(on a lossy file carrying an ICC blob the result is linear "
                "sRGB and the paste would give wrong colours). Increase djxl: "
                "libjxl >= 0.11.2 writes both profiles — "
                "https://github.com/libjxl/libjxl/releases")
        rgb, alpha = (planes if planes is not None
                      else read_png_to_numpy(png_path, target_depth=target_depth))
        if alpha is not None:
            pixels = np.dstack([rgb, alpha])
        else:
            pixels = rgb
        return pixels, original_icc, reason, mode

    elif mode == 'matrix':
        # PPM has no alpha channel: RGBA sources lose alpha in matrix mode.
        # (Use roundtrip/basic/none to preserve it.)
        logger.info(" >Matrix mode note: alpha channels are not preserved (PPM path)")
        decode_rec2020_linear(jxl_path, ppm_path, djxl_icc_path)
        djxl_icc = djxl_icc_path.read_bytes() if djxl_icc_path.exists() else None
        # A-033: the transform below starts from linear Rec.2020, so the
        # profile djxl wrote must say that is what it decoded into. djxl 0.13
        # ignores --color_space for a lossless master and writes the master's
        # own profile: pasting the original ICC over those pixels came out
        # about a stop darker, with an OK. Fail closed: the page is an error.
        if not djxl_icc or not _is_linear_rec2020_profile(djxl_icc):
            raise RuntimeError("--matrix: djxl did not decode into the requested "
                               "linear space")
        pixels = read_ppm_to_numpy(ppm_path)

        if target_icc_path:
            target_icc = load_target_icc(target_icc_path)
            final_pixels = apply_icc_transform(pixels, djxl_icc, target_icc, tmp_dir)
            final_icc = target_icc
        elif original_icc:
            final_pixels = apply_icc_transform(pixels, djxl_icc, original_icc, tmp_dir)
            final_icc = original_icc
        else:
            final_pixels = pixels
            final_icc = djxl_icc

        if target_depth == 8 and final_pixels.dtype == np.uint16:
            final_pixels = np.rint(final_pixels / 257).astype(np.uint8)
        elif target_depth == 16 and final_pixels.dtype == np.uint8:
            final_pixels = final_pixels.astype(np.uint16) * 257

        return final_pixels, final_icc, reason, mode

    elif mode == 'none':
        png_path = tmp_dir / "decoded_none.png"
        planes = _decode_planes_in_memory(jxl_path, [], target_depth)     # #681
        if planes is None:
            decode_auto_png(jxl_path, png_path)
        rgb, alpha = (planes if planes is not None
                      else read_png_to_numpy(png_path, target_depth=target_depth))
        if alpha is not None:
            pixels = np.dstack([rgb, alpha])
        else:
            pixels = rgb
        return pixels, None, reason, mode

    else:  # basic
        png_path = tmp_dir / f"{jxl_path.stem}_basic.png"
        icc_args, out_icc, orig_icc = _djxl_icc_args(tmp_dir)
        decode_auto_png(jxl_path, png_path, extra_args=icc_args)
        if _decoded_in_original_space(out_icc, orig_icc) is False:
            # M-2 of round 124's check: a lossy JXL carrying its profile as a
            # blob, with no profile in XMP -- djxl returned LINEAR sRGB and the
            # TIFF was written in it, tagged with djxl's profile: another
            # colour space than the photo's. Converted to the JXL's own
            # profile, as the roundtrip branch does.
            pixels, final_icc = _converted_from_linear_srgb(
                jxl_path, tmp_dir, png_path, orig_icc, None, target_depth)
            if original_icc and final_icc != original_icc:
                _mark_degraded(jxl_path, "--basic replaced the colour profile "
                                         "recorded in XMP with the JXL's", "basic")
            return pixels, final_icc, "Basic (converted: lossy ICC blob)", mode
        rgb, alpha = read_png_to_numpy(png_path, target_depth=target_depth)
        if alpha is not None:
            pixels = np.dstack([rgb, alpha])
        else:
            pixels = rgb
        djxl_icc = extract_icc_from_png(png_path)
        if djxl_icc:
            logger.debug(" >ICC extracted from djxl output")
        else:
            logger.debug(" >No ICC in djxl output")
        if original_icc and djxl_icc != original_icc:
            # --basic ignores the profile the encoder recorded in XMP: on a
            # "skip" file (pixels tagged sRGB, real profile in XMP) or a lossy
            # ICC blob the TIFF ends up in another colour space than the
            # master's — not a copy of it.
            _mark_degraded(jxl_path, "--basic replaced the colour profile "
                                     "recorded in XMP with djxl's", "basic")

        return pixels, djxl_icc, reason, mode


def _decode_output_is_ours(tiff_path: Path, src_paths=None) -> bool:
    """Does this TIFF carry the jxlphoto-src/srcsum marker this decoder writes
    into every output it produces — and, given `src_paths` (the group's JXLs
    in page order), does that marker name THESE JXLs?

    The marker is the difference between "a TIFF we decoded earlier, safe to
    re-decode over" and "the original master (scanner/camera/lightroom
    export), which must never be overwritten by a lossy decode". Its mere
    presence is not enough for the smart sync, though: a TIFF decoded from a
    DIFFERENT same-named JXL carries one too, and when an earlier run deleted
    that JXL the TIFF is the only copy of its photo (#268's missing half). So
    the sync passes `src_paths` and requires `_provenance_ok`, the predicate
    the --delete-skipped gate already uses. A read failure comes back with no
    markers and fails CLOSED (not ours).
    """
    info = (_read_source_markers_batch([tiff_path]).get(str(tiff_path))
            or {"src": None, "srcsum": None})
    if src_paths is None:
        return bool(info.get("src") or info.get("srcsum"))
    if _provenance_ok(info, list(src_paths), PROVENANCE_CHECK):
        return True
    # Guard off: a decode of ANOTHER path (a renamed folder) is still a TIFF
    # this tool wrote — never an original master, which carries no marker.
    return (not OVERWRITE_GUARD) and bool(info.get("src") or info.get("srcsum"))


def _jxl_exif_byteorder(jxl_path) -> str:
    """'>' when the JXL's Exif box holds big-endian (MM) EXIF, else '<' — the
    tifffile byteorder that gives the decoded TIFF the master's byte order
    (v2.25.0; the encoder keeps the TIFF's own). Read from the box headers
    with seeks; a bare codestream, no Exif box, a compressed (brob) one or
    an unreadable file give '<', tifffile's default."""
    try:
        with open(jxl_path, "rb") as f:
            end = f.seek(0, 2)
            pos = 0
            while pos + 8 <= end:
                f.seek(pos)
                size, typ = struct.unpack(">I4s", f.read(8))
                hdr = 8
                if size == 1:
                    size = struct.unpack(">Q", f.read(8))[0]
                    hdr = 16
                elif size == 0:
                    size = end - pos
                if size < hdr or pos + size > end:
                    break
                if typ == b"Exif":
                    # 4-byte offset to the TIFF header, then "II" or "MM".
                    f.seek(pos + hdr)
                    head = f.read(4)
                    if len(head) == 4:
                        off = struct.unpack(">I", head)[0]
                        f.seek(pos + hdr + 4 + off)
                        return ">" if f.read(2) == b"MM" else "<"
                    break
                if typ in (b"jxlc", b"jxlp"):
                    break        # metadata boxes come before the codestream
                pos += size
    except (OSError, struct.error):
        pass
    return "<"


_pixel_sum = _common._pixel_sum


def _read_pixsum_marker(tiff_path: Path):
    """The PIXSUM_PREFIX value this TIFF carries, or None when it has none.
    Raises when the read itself fails (the caller fails closed)."""
    r = _run_exiftool_argfile(["-j", "-XMP-dc:Relation", str(tiff_path)],
                              timeout=EXIFTOOL_TIMEOUT)
    if r.returncode != 0 or not r.stdout:
        raise RuntimeError(f"exiftool rc={r.returncode}: "
                           f"{_stderr_tail(r.stderr or 'no output')}")
    data = json.loads(r.stdout)
    rel = data[0].get("Relation") if data else None
    values = rel if isinstance(rel, list) else ([] if rel is None else [str(rel)])
    for v in values:
        v = str(v).strip()
        if v.startswith(PIXSUM_PREFIX):
            return v[len(PIXSUM_PREFIX):]
    return None


def _decoded_tiff_edited(tiff_path: Path, for_delete: bool = False):
    """Why an existing TIFF of OURS (its jxlphoto-src marker names these JXLs)
    must not be treated as this decoder's untouched output — or None.

    The marker survives an edit (Photoshop keeps the XMP), so it cannot tell
    "the decode we wrote" from "the decode, retouched since": the pixel sum
    can (D5 of the 2026-10-08 audit). A TIFF decoded before the sum existed
    carries none: the sync judges it as before, but with `for_delete` (the
    --delete-skipped gate and its dry-run preview) nothing proves it was not
    edited, so it cannot vouch for a deletion (A-004, the owner's decision
    #7). Fails closed: a sum that cannot be read or compared counts as an
    edit. Reads the whole TIFF, so it runs only where a TIFF is about to be
    overwritten or is about to vouch for a deletion."""
    try:
        recorded = _read_pixsum_marker(tiff_path)
    except Exception as e:
        return f"has a pixel record that could not be read ({e})"
    if recorded is None:
        if for_delete:
            return ("carries no pixel record (decoded before v2.8.1): nothing proves "
                    "it was not edited — decode it again with --overwrite to delete "
                    "the JXL")
        return None
    try:
        pages = int(recorded.split(":", 1)[0])
        with tifffile.TiffFile(str(tiff_path)) as tif:
            if pages < 1 or len(tif.pages) < pages:
                return (f"has {len(tif.pages)} page(s) where the decode wrote "
                        f"{pages} — it was EDITED after this tool decoded it")
            now = _pixel_sum(tif.pages[i].asarray() for i in range(pages))
    except Exception as e:
        return f"could not be read to compare with the decode ({e})"
    if now != recorded:
        return ("was EDITED after this tool decoded it (its pixels no longer "
                "match the decode)")
    return None


def _read_relation_tokens(tiff_path: Path) -> list:
    """The dc:Relation values of a file, stripped. Raises when the read
    itself fails (the caller fails closed)."""
    r = _run_exiftool_argfile(["-j", "-XMP-dc:Relation", str(tiff_path)],
                              timeout=EXIFTOOL_TIMEOUT)
    if r.returncode != 0 or not r.stdout:
        raise RuntimeError(f"exiftool rc={r.returncode}: "
                           f"{_stderr_tail(r.stderr or 'no output')}")
    data = json.loads(r.stdout)
    rel = data[0].get("Relation") if data else None
    values = rel if isinstance(rel, list) else ([] if rel is None else [rel])
    return [str(v).strip() for v in values]


def _skipped_tiff_reduced(final_tiff: Path, entries):
    """Why an existing TIFF (a skipped group's, ours by its marker) is NOT a
    full copy of its JXLs, or None (A-003): a --delete-skipped run must never
    delete a master on the strength of a reduced decode an EARLIER run wrote.

      (i)   it carries a jxlphoto-reduced token (this decoder since
            2.31.1-dev7);
      (ii)  a full page is shallower than the jxlphoto-depth of its JXL
            (--depth 8 of a 16-bit master), or below 16 bits where its JXL
            records no depth (only --depth 8 writes that: "cannot tell" is
            not "8 bits", the review of R4);
      (iii) its profile is A2B-only and its first JXL is lossy with an ICC
            blob: the decode converted from djxl's linear sRGB, an
            approximation of the master (_icc_a2b_only, R1 of 2026-10-08);
      (iv)  its first JXL carries a profile in XMP and the TIFF's first page
            embeds another one, or none (--basic, --matrix --target-icc); a
            page that inherits page 0's profile is not judged by it.
    (ii)-(iv) cover the TIFFs written before the token existed. A read that
    fails is "cannot tell": a reason too (keep)."""
    try:
        tokens = _read_relation_tokens(final_tiff)
    except Exception as e:
        return f"its marks could not be read to tell whether it is a reduced decode ({e})"
    reduced = sorted(t[len(REDUCED_PREFIX):] for t in tokens if t.startswith(REDUCED_PREFIX))
    if reduced:
        return f"is a reduced decode ({', '.join(reduced)}), not a copy of the master"
    full = [e for e in entries if not e[2] and not (int(e[4] or 0) & 1)]
    try:
        with tifffile.TiffFile(str(final_tiff)) as tif:
            pages = [p for p in tif.pages
                     if not (int(getattr(p, "subfiletype", 0) or 0) & 1)]
            bits = [int(p.bitspersample) for p in pages]
            tiff_icc = None
            if tif.pages:
                _tag = tif.pages[0].tags.get(34675)
                tiff_icc = bytes(_tag.value) if _tag is not None else None
    except Exception as e:
        return f"could not be read to tell whether it is a reduced decode ({e})"
    for e, b in zip(full, bits):
        if e[6] and b < int(e[6]):
            return (f"has a {b}-bit page where its JXL {Path(e[0]).name} records "
                    f"{e[6]} bits (--depth 8?), so it is not a copy of the master")
        if not e[6] and b < 16:
            # No jxlphoto-depth (a master written before that mark, another
            # program's JXL): this decoder writes 16 bits for one unless
            # --depth 8 was typed, and the run that does calls it a reduced
            # decode ("unrecorded bit depth", fail closed) — so does this one.
            return (f"has a {b}-bit page where its JXL {Path(e[0]).name} records no bit "
                    f"depth (--depth 8?): it cannot be told a copy of the master")
    main = Path(entries[0][0]) if entries else None
    if main is not None and tiff_icc and _icc_a2b_only(tiff_icc):
        blob = _header_lossy_icc_blob(main)
        if blob is None:
            return ("its profile has no B2A table and the JXL's header could not be read "
                    "to tell whether the decode was an approximation")
        if blob:
            return ("its JXL stores a scanner profile (no B2A table) as a lossy ICC blob: "
                    "the TIFF's colours are an approximation, not a copy of the master")
    if main is not None and not (entries and entries[0][3]):
        # (A page that inherits page 0's profile is written without one.)
        try:
            carried = extract_icc_from_xmp(main)
        except Exception as e:
            return f"the JXL's profile could not be read to compare with the TIFF's ({e})"
        if carried and not tiff_icc:
            return ("has no colour profile where its JXL carries one (--basic?), so it is "
                    "not a copy of the master")
        if carried and bytes(carried) != tiff_icc:
            return ("its colour profile is not the one its JXL carries (--basic or "
                    "--matrix --target-icc?), so it is not a copy of the master")
    return None


def _refuse_another_photo(tasks, workers, strict=False):
    """Round 130 (#1129): an existing TIFF of ANOTHER photo is neither "up to
    date" nor decoded over (_common._find_other_photos: the rules). Without
    --overwrite a TIFF this tool did not write is left to the refusal it has
    always had (an original master). Returns (the tasks left, how many were
    refused)."""
    cases = []
    for t in tasks:
        if _path_state(t["final_tiff"]) == _PATH_PRESENT:
            cases.append(_common._OutputCase(
                str(t["main_jxl"]), t["main_jxl"], t["final_tiff"],
                not _would_overwrite_group(t["entries"], t["final_tiff"]), t["entries"]))

    def moments(c):
        found = (_common._jxl_says(e[0]).moment for e in c.data)
        return [m for m in found if m is not None]

    def its_pixels(c):
        with tifffile.TiffFile(str(c.out)) as tif:
            return _page_array_strict(tif, 0)

    def scene(c):
        return _common._other_scene_why(
            lambda: _common._jxl_picture(_G, c.data[0][0]), lambda: its_pixels(c), middle=True)

    def proof(c):
        """Does this JXL hold the photo of that TIFF? It was made from it, that TIFF
        was decoded from it (and perhaps worked on since), or every page of the two
        is one picture. That it is a decode of ours says nothing: of which JXL?"""
        with contextlib.suppress(OSError):
            if _file_content_id(c.out) in _common._jxl_says(c.data[0][0]).sums:
                return None
        jxls = [e[0] for e in c.data]
        if _common._decoded_from(_G, c.out, jxls):
            return None
        with tifffile.TiffFile(str(c.out)) as tif:
            # A page that no JXL holds would be lost; the small preview may go.
            if len(tif.pages) < len(jxls) or not all(
                    p.is_reduced for p in tif.pages[len(jxls):]):
                return "that TIFF has other pages than the JXL(s) of its name hold"
            same = all(_same(_page_array_strict(tif, i), j) for i, j in enumerate(jxls))
        return None if same else ("that TIFF is not the one this JXL was made from, nor decoded "
                                  "from it, nor the same picture")

    def _same(page, jxl):
        mine, theirs = _common._canon_pixels(page), _canon_decode(jxl)
        if _common._same_picture(mine, theirs, not _common._says_lossy(_G, jxl)):
            return True
        # An 8-bit TIFF of this JXL (--depth 8): the JXL gives every one of its values back.
        return (page.dtype == np.uint8 and mine.shape == theirs.shape
                and np.array_equal(mine // 257, (theirs.astype(np.uint32) + 128) // 257))

    def _canon_decode(jxl):
        with tempfile.TemporaryDirectory(prefix="jxl_verify_", dir=TEMP_DIR) as tmp:
            return _common._canon_pixels(_decode_jxl_for_verify(
                jxl, Path(tmp), require_original_space=True))

    skips = []
    # Where an original was set aside, a TIFF that is there now can be a new
    # scan under the old name, and in no JXL yet (_common._aside_left).
    left = _common._aside_left(_G, {str(c.out) for c in cases if not c.skip})
    other, _n = _common._find_other_photos(
        _G, cases, moments, lambda c: _common._image_says(c.out), workers=workers,
        deleting=DELETE_SOURCE,
        left=lambda c, s: "" if c.skip else left(c.out, False, s), proof=proof, scene=scene,
        skips=skips)
    # A TIFF whose record names another JXL is named below in any case and kept
    # (_decode_output_is_ours), exit 0: here only whether the folder was renamed. One
    # without a record too: an original.
    # Where this run deletes and drops the folders, its strict guard wants a proof of every
    # output that is there, skipped or not, and names what has none: no probe.
    _common._say_skips(_G, _common._settle_skips(
        _G, [] if strict else skips, dict(other), lambda c: proof(c) is None,
        lambda _c, said: said != "elsewhere", _SKIPS, workers=workers, whole=False), "JXL(s)", "TIFF",
        ". --provenance content takes them by their bytes")
    if other and OVERWRITE is not True:
        marks = _read_source_markers_batch(sorted({o.out for o in other.values()}))
        other = {k: o for k, o in other.items()
                 if any((marks.get(str(o.out)) or {}).get(m) for m in ("src", "srcsum"))}
    other = _common._say_other_photos(
        _G, other, "NOT DECODED: {n} JXL(s) whose TIFF name is taken by another photo. Both "
        "files of each stay as they are.",
        "Give one of the two another name, move that TIFF to another folder, or choose another "
        "output folder.",
        f"The same photo, its time changed in the JXL: {_common._alone('JXL')}. Changed in the "
        "TIFF: change it in the JXL too (--overwrite would put the old time back).")
    return [t for t in tasks if str(t["main_jxl"]) not in other], len(other)


def _would_overwrite_group(page_entries, final_path: Path) -> bool:
    """Would this run write OVER an existing TIFF for this group — the
    --overwrite case, or the smart sync's "JXL newer" direction? Timestamps
    only; the marker checks happen in main() (batched) and at conversion. An
    unreadable stat means the run would attempt it, so it counts (fail closed
    for the provenance check that consumes this).

    Round 122 (U-31): a TIFF that cannot be looked at counts too (it used to
    be "absent" here, and its provenance was never read)."""
    _state = _path_state(final_path)
    if _state == _PATH_ABSENT:
        return False
    if _state == _PATH_UNREADABLE:
        return True
    if OVERWRITE is True:
        return True
    if OVERWRITE == "smart":
        try:
            newest = max(j.stat().st_mtime for j, *_rest in page_entries)
            return newest > final_path.stat().st_mtime
        except (OSError, ValueError):
            return True
    return False


def _not_ours_why(tiff_path: Path) -> str:
    """The second half of a "this TIFF ..." refusal: a different JXL's decode
    (it carries a marker, just not of these sources) or an original master
    (no marker at all). Only called on a refusal, so the extra read is rare."""
    if _decode_output_is_ours(tiff_path):
        return ("carries the jxlphoto-src marker of a DIFFERENT JXL — it is "
                "another photo's decode, and the only copy of that photo if its "
                "JXL was deleted. Rename one of them or decode into another "
                "folder" + ("" if PROVENANCE_CHECK == "content" else
                            "; if these JXLs MOVED, re-run with --provenance "
                            "content") + f". Renamed folder? See {GUARD_DOC_URL}")
    try:
        _unread = bool((_read_source_markers_batch([tiff_path]).get(str(tiff_path))
                        or {}).get("unread"))
    except Exception:
        _unread = True
    if _unread:
        # A-147: "cannot tell" is not "no marker": --overwrite is not the way
        # out (the provenance block refuses an unread TIFF with it too).
        return ("could not be read, so its jxlphoto-src marker cannot be told — "
                "it is kept as it is. Re-run once exiftool reads the file again")
    return ("carries no jxlphoto-src marker, so it is not a file this tool "
            "decoded — it looks like the original master. Re-run with "
            "--overwrite to replace it anyway.")


def _original_tiffs_among(paths) -> list:
    """The TIFFs among `paths` (the refused outputs of a run) that carry no
    jxlphoto-src/srcsum marker: original masters, for the summary's
    "Refused (N)" line (P-37). One batch read, only when something was
    refused. A file whose marks could not be read is not counted ("cannot
    tell" is not "no marker", #563); a decode of another JXL carries one."""
    paths = [str(p) for p in (paths or []) if p]
    if not paths:
        return []
    try:
        marks = _read_source_markers_batch([Path(p) for p in paths])
    except Exception:
        return []
    out = []
    for p in paths:
        info = marks.get(p) or {}
        if info and not info.get("unread") and not (info.get("src") or info.get("srcsum")):
            out.append(p)
    return out


def _fewer_pages_than_group(tiff_path: Path, page_entries) -> bool:
    """Does the existing TIFF hold fewer full pages than the group's JXLs
    (#703)? A split decoded while a page was missing writes a valid, shorter
    TIFF; when the page comes back with its old date, the TIFF is still the
    newest file of the group, and the sync called it up to date for good.
    Full pages only (NewSubfileType bit 0 clear): the JPEG preview and the
    thumbnail pages are reduced ones. Read only for a group of more than one
    full page (a few KB of IFDs). A TIFF that cannot be read is not up to
    date either."""
    # A thumbnail entry is written with SubfileType 1 whatever was recorded
    # (a SubIFD thumbnail, an archive without the marker): counted by its
    # flag too, or that TIFF looked short on every sync (review N2).
    want = sum(1 for e in page_entries if not e[2] and not (int(e[4] or 0) & 1))
    if want <= 1:
        return False
    try:
        with tifffile.TiffFile(str(tiff_path)) as tif:
            have = sum(1 for p in tif.pages
                       if not (int(getattr(p, "subfiletype", 0) or 0) & 1))
    except Exception:
        return True
    return have < want


def _would_skip_group(page_entries, final_path: Path) -> bool:
    """Would convert_multipage_jxl_group report SKIP for this group?

    Mirrors the decision at the top of that function exactly, including its
    TOCTOU fallback (an unreadable stat means "stale, convert it") and its
    marker rule: in BOTH mtime directions a skip is admitted only on the
    jxlphoto-src marker — a marker-less original master comes back "refused",
    never "skipped". Used only by the dry-run preview of --delete-skipped: a
    destructive option that cannot be previewed is the wrong kind of opt-in.
    Round 122 (U-31): a TIFF that cannot be looked at is no skip.
    """
    if _path_state(final_path) != _PATH_PRESENT:
        return False
    if OVERWRITE is False:
        return True
    if OVERWRITE == "smart":
        try:
            newest = max(j.stat().st_mtime for j, _, _, _, _, _, _ in page_entries)
            if (newest <= final_path.stat().st_mtime
                    and not _fewer_pages_than_group(final_path, page_entries)):
                # The mtime says "up to date" — but the real run admits the
                # skip ONLY on the marker: a marker-less TIFF is an original
                # master, reported "refused" (never "skipped"), and a refusal
                # must never let --delete-skipped delete the JXL on the
                # strength of a file this decoder never produced. The marker
                # must name THESE JXLs (another same-named JXL's decode is
                # refused too).
                return _decode_output_is_ours(
                    final_path, [e[0] for e in page_entries])
            # JXL newer → the real run reconverts, or — when the existing TIFF
            # is an original master (no jxlphoto-src marker) — REFUSES. A
            # refusal is NOT a skip: the TIFF on disk is not this JXL's decode
            # (the JXL is newer than it, and it never went through this tool),
            # so it proves nothing about the JXL and must never let
            # --delete-skipped delete it. Either way: not a skip.
            return False
        except (OSError, ValueError):
            return False
    return False        # OVERWRITE True: always reconvert, never a skip


def convert_multipage_jxl_group(main_jxl, page_entries, write_path, final_path, target_icc_path=None):
    """
    Convert a group of JXLs belonging to the same multi-page TIFF into a single
    multi-page TIFF.

    page_entries: sorted list of (jxl_path, page_idx, is_thumbnail, icc_inherited,
                                  subfiletype, grayscale, depth) tuples.
    """
    # The pool submits every task up front, so a run that has given up cannot
    # stop scheduling — it stops HERE instead. Queued files return untouched
    # and are reported as "not attempted", never as errors.
    _why = _aborted()
    if _why:
        return str(main_jxl), "aborted", _why

    # Round 122 (U-31): a TIFF whose state cannot be read is the group's error
    # (never "absent": the decode would then be written over it unjudged).
    _out_state = _path_state(final_path)
    if _out_state == _PATH_UNREADABLE:
        n, total = next_count()
        logger.error(f"[{n}/{total}] ERROR | {main_jxl.name} | the existing output "
                     f"{final_path.name} cannot be looked at (access denied?): nothing "
                     f"was written and the JXLs are kept")
        return str(main_jxl), "error", (f"the existing output {final_path.name} cannot "
                                        f"be looked at: nothing written, JXLs kept")
    already_exists = _out_state == _PATH_PRESENT
    # The JXLs whose decode an existing TIFF must record to count as "ours"
    # (see _decode_output_is_ours): page order, as the marker was written.
    _group_srcs = [e[0] for e in page_entries]

    if already_exists:
        if OVERWRITE is False:
            n, total = next_count()
            logger.info(f"[{n}/{total}] SKIP (exists) | {main_jxl.name}")
            return str(main_jxl), "skipped", str(final_path)
        # Round 127 fix pass 6 (m2 of fix-check 5): an original this toolkit
        # sent beside its JXL (--on-imperfect) is never written over, with
        # --overwrite and --no-overwrite-guard too: once its photo is gone it
        # may be the only copy of that version.
        _sent_why = _sent_original_words(final_path)
        if _sent_why:
            n, total = next_count()
            logger.warning(f"[{n}/{total}] KEEP (refusing to overwrite "
                           f"{final_path.name}: {_sent_why}) | {main_jxl.name}")
            _note_kept_line(main_jxl, f"[{n}/{total}] KEEP (refusing to overwrite "
                            f"{final_path.name}: {_sent_why}) | {main_jxl.name}")
            return str(main_jxl), "refused", str(final_path)
        elif OVERWRITE == "smart":
            # Use the newest JXL mtime in the group for sync decision
            try:
                newest_jxl_mtime = max(j.stat().st_mtime for j, _, _, _, _, _, _ in page_entries)
                final_mtime = final_path.stat().st_mtime
            except OSError:
                # A file vanished mid-run (TOCTOU): treat as stale and attempt
                # the conversion instead of crashing the whole batch.
                newest_jxl_mtime, final_mtime = 1, 0
            # #703: a TIFF shorter than its group is never up to date: it was
            # decoded while a page was missing, and that page came back.
            _short_tiff = (newest_jxl_mtime <= final_mtime
                           and _fewer_pages_than_group(final_path, page_entries))
            if newest_jxl_mtime <= final_mtime and not _short_tiff:
                # The mtime says "up to date" — but only a jxlphoto-src marker
                # says the TIFF is actually THIS decoder's output. An original
                # master (scanner/camera/lightroom export) that was re-saved,
                # touched, restored from a backup or re-synced by a cloud drive
                # carries a NEWER mtime than the JXL beside it; returning
                # "skipped" here would admit that JXL to --delete-skipped and
                # delete it on the strength of a file this decoder never
                # produced.
                #
                # Status "refused", NOT "skipped" — the same rule as the
                # "JXL newer" branch below, applied in BOTH mtime directions:
                # the marker, never the timestamp, is what a skip is admitted
                # on. An explicit --overwrite is the way to say "I know what
                # I am doing".
                if not _decode_output_is_ours(final_path, _group_srcs):
                    n, total = next_count()
                    logger.warning(f"[{n}/{total}] KEEP (refusing to treat "
                                   f"{final_path.name} as up to date: this TIFF "
                                   f"{_not_ours_why(final_path)}) | {main_jxl.name}")
                    _note_kept_line(main_jxl, f"[{n}/{total}] KEEP (refusing to treat "
                                   f"{final_path.name} as up to date: this TIFF "
                                   f"{_not_ours_why(final_path)}) | {main_jxl.name}")
                    return str(main_jxl), "refused", str(final_path)
                n, total = next_count()
                logger.info(f"[{n}/{total}] SKIP (sync: TIFF up to date) | {main_jxl.name}")
                return str(main_jxl), "skipped", str(final_path)
            if not _decode_output_is_ours(final_path, _group_srcs):
                # The JXL is newer, but the TIFF on disk is an ORIGINAL MASTER
                # (no jxlphoto-src marker — never through this decoder), or the
                # decode of a DIFFERENT same-named JXL (its marker names other
                # sources; main() normally refuses those before the pool, this
                # is the last line). Overwriting it would destroy the only copy
                # of the master — or of that other photo, once an earlier run
                # deleted its JXL. Refuse; for a marker-less master an explicit
                # --overwrite is the way to say "I know what I am doing".
                #
                # Status "refused", NOT "skipped": a skip admits the source to
                # --delete-skipped, and this TIFF is not the JXL's decode — the
                # JXL would be deleted on the strength of an unrelated (or
                # older) file, with a KEEP line right above the DELETED one.
                n, total = next_count()
                logger.warning(f"[{n}/{total}] KEEP (refusing to overwrite "
                               f"{final_path.name}: this TIFF "
                               f"{_not_ours_why(final_path)}) | {main_jxl.name}")
                _note_kept_line(main_jxl, f"[{n}/{total}] KEEP (refusing to overwrite "
                               f"{final_path.name}: this TIFF "
                               f"{_not_ours_why(final_path)}) | {main_jxl.name}")
                return str(main_jxl), "refused", str(final_path)
            # Ours by the marker — but the marker survives a retouch, so the
            # pixels decide (D5 of the 2026-10-08 audit): decoding over an
            # edited TIFF would throw the edit away. Same answer as for a
            # master: refused, and --overwrite says "replace it anyway".
            _edited = _decoded_tiff_edited(final_path)
            if _edited:
                n, total = next_count()
                logger.warning(f"[{n}/{total}] KEEP (refusing to overwrite "
                               f"{final_path.name}: this TIFF {_edited}. Re-run "
                               f"with --overwrite to replace it anyway) | "
                               f"{main_jxl.name}")
                _note_kept_line(main_jxl, f"[{n}/{total}] KEEP (refusing to overwrite "
                               f"{final_path.name}: this TIFF {_edited}. Re-run "
                               f"with --overwrite to replace it anyway) | "
                               f"{main_jxl.name}")
                return str(main_jxl), "refused", str(final_path)
            logger.info(" >SYNC: "
                        + ("the TIFF holds fewer pages than its JXLs"
                           if _short_tiff else "JXL newer than TIFF")
                        + f", reconverting | {main_jxl.name}")

    # --overwrite (OVERWRITE True) over an existing TIFF.
    _replaces_edited = _replaces_unchecked = None
    if already_exists and OVERWRITE is True:
        if DELETE_SOURCE and not _decode_output_is_ours(final_path):
            # The owner's decision #6: in a run that deletes, a TIFF without
            # its own jxlphoto-src marker (an original master, or one whose
            # marks could not be read) is never replaced, even with
            # --overwrite — the JXL would then be deleted behind a decode of
            # itself, and the master would exist nowhere. "refused", never
            # "skipped" (a skip admits the source to --delete-skipped).
            n, total = next_count()
            logger.warning(f"[{n}/{total}] KEEP (refusing to overwrite "
                           f"{final_path.name}: this TIFF carries no jxlphoto-src marker "
                           f"of its own, so it looks like the original master — a run "
                           f"that deletes never replaces it, even with --overwrite) | "
                           f"{main_jxl.name}")
            _note_kept_line(main_jxl, f"[{n}/{total}] KEEP (refusing to overwrite "
                           f"{final_path.name}: this TIFF carries no jxlphoto-src marker "
                           f"of its own, so it looks like the original master — a run "
                           f"that deletes never replaces it, even with --overwrite) | "
                           f"{main_jxl.name}")
            return str(main_jxl), "refused", str(final_path)
        # A-059 (the transcoder's rule for its exports, Q1): replacing a
        # decode retouched since is said, never refused — --overwrite asked
        # for it. No pixel record: nothing to say.
        _was = _decoded_tiff_edited(final_path)
        if _was and "EDITED" in _was:
            _replaces_edited = _was
        elif _was:
            _replaces_unchecked = _was

    overwritten = already_exists
    # What was just judged safe to replace; the swap replaces only that (#560).
    try:
        _judged_outputs[os.path.normcase(str(final_path))] = (
            final_path.stat() if already_exists and not _common._from_behind_link(_G, main_jxl)
            else None)
    except OSError:
        _judged_outputs[os.path.normcase(str(final_path))] = None

    try:
        write_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass

    # Never write under the final name without staging: a run killed
    # externally (idle-timeout kill, Ctrl+C, power loss) would leave a
    # TRUNCATED file at the final path with a NEW mtime, which the next
    # smart-sync run then treats as up to date forever. Write to a uuid temp
    # BESIDE the final and swap it in with an atomic same-folder os.replace
    # only after the integrity check passed — so the final name only ever
    # names a verified, complete file.
    #
    # The temp ends in ".tmp", NOT the final extension (the v2.1.1 repair-jbrd
    # rule: ".tmp, not .jxl"): a run killed between the write and the
    # os.replace below would otherwise leave an adoptable
    # "<uuid>_<name>.tif" beside the final — this folder is scanned again on
    # the next run, and the orphan would be picked up as real input.
    # os.replace does not care about the extension.
    _promote_local = write_path == final_path
    if _promote_local:
        write_path = final_path.parent / f"{uuid.uuid4().hex}_{final_path.name}.tmp"

    # NOTE: write_path can NEVER equal final_path here any more — the local
    # (non-staging) write went to the uuid ".tmp" above, and the staging run
    # never started at the final path — so the exception handler below has no
    # "did this run overwrite a pre-existing final?" case to guard: the final
    # name is only ever touched by the atomic os.replace after integrity,
    # and a pre-existing output is preserved by construction.

    with tempfile.TemporaryDirectory(prefix="tiff_", dir=TEMP_DIR) as tmp:
        tmp_dir = Path(tmp)
        try:
            page_arrays = []
            # (page_idx, is_thumb) -> extrasamples for a 2nd/4th channel; a
            # page's (index, role) pair is unique within a group.
            _page_es = {}
            # (page_idx, is_thumb) -> the page's private tags (TIFFTAG_PREFIX).
            _page_tt = {}
            page_icc = None
            strategy = "unknown"
            # (page_idx, is_thumb) -> the page's own IFD tags (A-023), for a
            # page whose EXIF block cannot be read raw only (round 119).
            _page_res = {}
            _page_ifd = {}
            # (page_idx, is_thumb) -> the page's EXIF block read raw, None when
            # it cannot be (round 119: _page_exif_block).
            _page_blk = {}
            # A-023 d.: a page whose tags the batch read could not read is
            # "cannot tell": no TIFF without them, the group is an error.
            _unread = [e[0] for e in page_entries
                       if os.path.normcase(str(e[0])) in _page_ifd_unread]
            if _unread:
                raise RuntimeError(
                    f"the page tags of {Path(_unread[0]).name} could not be read "
                    f"(ExifTool gave no answer for it): no TIFF written, run again")
            # Round 115 (U-04): nothing is decoded from a JXL whose codestream
            # is not the one its integrity record names (a bit changed in a
            # lossless codestream can decode with exit 0 and other pixels),
            # nor from one that cannot be checked; the existing TIFF stays.
            for _e in page_entries:
                _cs_why = _codesum_why(_e[0])
                if _cs_why:
                    raise RuntimeError(
                        (_cs_why if Path(_e[0]) == Path(main_jxl)
                         else f"{Path(_e[0]).name}: {_cs_why}")
                        + " -- nothing decoded from it, its JXLs kept")

            for jxl_path, page_idx, is_thumb, icc_inherited, subfiletype, grayscale, depth in page_entries:
                # Decide target depth according to policy and original depth marker.
                # Explicit --depth 8 forces 8-bit output for backward compatibility.
                original_depth = depth  # may be None for old JXLs
                if DJXL_OUTPUT_DEPTH == 8:
                    target_depth = 8
                elif DEPTH_POLICY == "force16" or original_depth is None:
                    target_depth = 16
                elif DEPTH_POLICY == "preserve_original":
                    target_depth = original_depth
                else:  # preserve_thumbnails
                    target_depth = 8 if (is_thumb and original_depth == 8) else 16

                if target_depth == 8 and (original_depth is None or original_depth > 8):
                    # None: a JXL without the depth marker — cannot prove it
                    # was 8-bit, so it counts as deeper (fail closed).
                    _mark_degraded(jxl_path, (
                        f"--depth 8 from a {original_depth}-bit source"
                        if original_depth else
                        "--depth 8 from a source of unrecorded bit depth"), "depth8")
                pixels, icc_data, page_reason, page_strategy = decode_jxl_to_numpy(
                    jxl_path, tmp_dir, target_icc_path, target_depth=target_depth
                )
                page_arrays.append((pixels, page_idx, is_thumb, icc_data, icc_inherited, subfiletype, grayscale, target_depth))
                _page_es[(page_idx, is_thumb)] = _extrasamples_kwarg(jxl_path)
                _page_tt[(page_idx, is_thumb)] = _tifftag_extratags(jxl_path)
                _page_blk[(page_idx, is_thumb)] = _page_exif_block(jxl_path)
                if _page_blk[(page_idx, is_thumb)] is None:
                    _page_res[(page_idx, is_thumb)] = _page_resolution_kwargs(jxl_path)
                    _page_ifd[(page_idx, is_thumb)] = _page_ifd_extratags(jxl_path)
                # Use ICC/strategy from the first (main/anchor) page for the whole TIFF
                if not is_thumb and page_icc is None:
                    page_icc = icc_data
                    strategy = page_strategy
                elif strategy == "unknown":
                    # A group of ONLY thumbnail pages has no anchor page to
                    # adopt the strategy from, so it stayed "unknown" — and
                    # "unknown" != 'none', so under --none a thumb-only output
                    # got the full XMP/IPTC copy, provenance markers and a JPEG
                    # preview that None mode explicitly forbids. Fall back to
                    # the first page seen; a later real page still overrides it
                    # via the branch above.
                    strategy = page_strategy

            if not page_arrays:
                raise RuntimeError("No pages to write")

            # Sort by page index just in case
            page_arrays.sort(key=lambda x: x[1])
            # A-026 (the owner's decision #17): the thumbnail pages the encoder
            # left out come back rebuilt from the main image, at their place.
            _rebuilt = _rebuild_dropped_pages(page_arrays, page_entries, main_jxl.name)
            _rebuilt_pos = {r[1] for r in _rebuilt}
            if _rebuilt:
                page_arrays = sorted(page_arrays + _rebuilt, key=lambda x: x[1])

            is_multipage = len(page_arrays) > 1

            compression_map = {"uncompressed": None, "lzw": "lzw", "zip": "zlib", "none": None}
            tiff_comp = compression_map.get(TIFF_COMPRESSION, "zlib")

            # Write TIFF (single or multi-page).
            # metadata=None suppresses tifffile's shaped-JSON ImageDescription;
            # software='' suppresses the default "tifffile.py" Software tag.
            # Both otherwise leak into the final TIFF when the source JXL has no
            # EXIF/XMP to overwrite them (e.g. consumer JXLs, None mode).
            # The pages exactly as written, for the PIXSUM_PREFIX record.
            _written_pages = []
            # (page_idx, is_thumb) -> (its page in the file, samples per pixel)
            _file_page_of = {}
            # JPEG preview: only for single-page, non-None groups (None mode
            # keeps the v1.6.0 minimal-output contract; a multi-page TIFF has
            # no single image to preview). Written as page 1 by this same
            # writer (#681), before copy_metadata like the rebuild it replaces.
            _want_preview = ADD_JPEG_PREVIEW and not is_multipage and strategy != 'none'
            # The TIFF in the master's byte order (II/MM, v2.25.0).
            with tifffile.TiffWriter(str(write_path),
                                     byteorder=_jxl_exif_byteorder(main_jxl)) as tif_writer:
                try:
                    write_method = tif_writer.write
                except AttributeError:
                    write_method = tif_writer.save

                for i, (pixels, page_idx, is_thumb, entry_icc, entry_inherited, entry_subfiletype, entry_grayscale, target_depth) in enumerate(page_arrays):
                    kwargs = {
                        'compression': tiff_comp,
                        'metadata': None,
                        'software': '',
                    }
                    if entry_grayscale or pixels.ndim == 2:
                        # Restore single-channel grayscale page as 2D
                        if pixels.ndim == 3:
                            if pixels.shape[2] == 2:
                                # Grayscale + alpha: keep both, alpha as extrasample
                                kwargs['photometric'] = 'minisblack'
                                kwargs['extrasamples'] = _page_es.get((page_idx, is_thumb), 'UNASSALPHA')
                            else:
                                pixels = pixels[:, :, 0]
                                kwargs['photometric'] = 'minisblack'
                        else:
                            kwargs['photometric'] = 'minisblack'
                    elif pixels.ndim == 3 and pixels.shape[2] == 2:
                        # Gray+alpha from a JXL WITHOUT the encoder's grayscale
                        # marker (third-party files, --strip): same handling,
                        # otherwise tifffile would reject "expected 3, got 2".
                        kwargs['photometric'] = 'minisblack'
                        kwargs['extrasamples'] = _page_es.get((page_idx, is_thumb), 'UNASSALPHA')
                    elif pixels.ndim == 3 and pixels.shape[2] == 4:
                        # Preserve RGBA (alpha channel) in the output TIFF
                        kwargs['photometric'] = 'RGB'
                        kwargs['extrasamples'] = _page_es.get((page_idx, is_thumb), 'UNASSALPHA')
                    else:
                        kwargs['photometric'] = 'RGB'
                    # Attach ICC only to pages that carried their own ICC.
                    # Inherited pages are reconstructed without an ICC tag,
                    # matching the original TIFF structure.
                    if entry_icc and not entry_inherited:
                        kwargs['iccprofile'] = entry_icc
                    # Restore the original SubfileType when it was non-zero.
                    # Thumbnails are marked with subfiletype=1 regardless.
                    # Values tifffile refuses on its own parameter (4/MASK, used
                    # by film scanners for the IR page) go in as a raw tag —
                    # see _page_subfiletype_kwargs.
                    if page_idx in _rebuilt_pos and entry_subfiletype not in (0, 1):
                        # A rebuilt page takes the SubfileType its record names.
                        kwargs.update(_page_subfiletype_kwargs(entry_subfiletype))
                    elif is_thumb:
                        kwargs['subfiletype'] = 1
                    elif entry_subfiletype:
                        kwargs.update(_page_subfiletype_kwargs(entry_subfiletype))
                    # Private tags exiftool cannot copy (TIFFTAG_PREFIX), beside
                    # a raw SubfileType tag when there is one.
                    if _page_tt.get((page_idx, is_thumb)):
                        kwargs['extratags'] = (list(kwargs.get('extratags', ()))
                                               + _page_tt[(page_idx, is_thumb)])
                    # A page whose EXIF block cannot be read raw (round 119):
                    # its own resolution, every page (A-023, A-024); its other
                    # IFD tags of the fixed list on a page after the first --
                    # the first gets them from copy_metadata. Any other page
                    # gets its block's tags by _patch_tiff_pages below.
                    kwargs.update(_page_res.get((page_idx, is_thumb)) or {})
                    if i > 0 and _page_ifd.get((page_idx, is_thumb)):
                        kwargs['extratags'] = (list(kwargs.get('extratags', ()))
                                               + _page_ifd[(page_idx, is_thumb)])

                    if strategy == 'none' and i == 0:
                        # #1112: with the pixels, so it costs no ExifTool run
                        # and ExifTool adds nothing of its own.
                        _packet = _none_mark_packet([e[0] for e in page_entries])
                        kwargs['extratags'] = (list(kwargs.get('extratags', ()))
                                               + [(700, 1, len(_packet), _packet, True)])

                    _preview = _preview_icc = None
                    if _want_preview and i == 0:
                        # ICC: the page's own; a page whose ICC was INHERITED
                        # converts with None — the preview must not stand for
                        # a profile the original page never had.
                        _preview_icc = None if entry_inherited else page_icc
                        if _preview_icc is None:
                            _preview_icc = kwargs.get('iccprofile')
                        logger.info(f" >Adding JPEG preview to {write_path.name}...")
                        try:
                            _preview = _jpeg_preview_array(pixels, _preview_icc)
                        except Exception as e:
                            logger.warning(f"Preview generation failed: {e}")
                            import traceback
                            logger.debug(f"Preview error traceback: {traceback.format_exc()}")
                    write_method(pixels, **kwargs)
                    _written_pages.append(pixels)
                    _file_page_of[(page_idx, is_thumb)] = (
                        i, 1 if pixels.ndim == 2 else int(pixels.shape[2]))
                    if _preview is not None:
                        write_method(_preview[0], **_preview_page_kwargs(_preview[0]))
                        # "with ICC" only when one converted it: an INHERITED
                        # page gets None on purpose (#film-scan IR pages).
                        logger.info(f" >Added JPEG preview ({_preview[1][0]}x{_preview[1][1]})"
                                    + (" with ICC" if _preview_icc else " (no ICC on this page)"))
            _pixsum = _pixel_sum(_written_pages)
            # Round 123 (the checker's N-5): the page each JXL's pixels -- and
            # its tag box's tags -- went into, for the delete gate.
            for _pe in page_entries:
                _fp = _file_page_of.get((_pe[1], _pe[2]))
                if _fp is not None:
                    _tagbox_file_page[os.path.normcase(str(_pe[0]))] = _fp[0]
            del _written_pages

            if ADD_JPEG_PREVIEW and is_multipage:
                logger.info(f" >Skipping JPEG preview for multi-page TIFF ({len(page_arrays)} pages)")

            meta_ok = True
            # Round 119: each page's EXIF block, as stored, into its page of
            # the TIFF -- after tifffile, before ExifTool's one rewrite (which
            # moves what it must and keeps the rest), before the pixel proof.
            _jxl_by_key = {(e[1], e[2]): e[0] for e in page_entries}
            _first_key = next((k for k in sorted(_page_blk, key=lambda k: (k[1], k[0]))
                               if k[0] == 0), None)
            _first_block = _page_blk.get(_first_key) if _first_key is not None else None
            _patch_plans = {}
            for _key, (_fp, _samples) in _file_page_of.items():
                if _key[0] in _rebuilt_pos:
                    # A page rebuilt from the main image (A-026) has no JXL
                    # and no tags of its own: tifffile's 1/1 resolution goes
                    # too (U-23), nothing else is written.
                    _patch_plans[_fp] = {"set_tags": {}, "remove": set(_PATCH_RESOLUTION_TAGS),
                                         "subdirs": None, "maker_note": None,
                                         "src_bo": None, "mn0": None, "mn": None, "plain": None,
                                         "left_out": [], "jxl": main_jxl, "rebuilt": True}
                    continue
                if _page_blk.get(_key) is None:
                    continue
                _patch_plans[_fp] = _page_patch_plan(_jxl_by_key[_key], _page_blk[_key], _fp,
                                                     _samples, _first_block)
                _patch_plans[_fp]["jxl"] = _jxl_by_key[_key]
            _patch_problem = _patch_tiff_pages(write_path, _patch_plans)
            if _patch_problem:
                meta_ok = False
                logger.error(f"  METADATA COPY FAILED (the EXIF of each page could not be "
                             f"written into the TIFF: {_patch_problem}) | {main_jxl.name}")
            for _fp, _plan in _patch_plans.items():
                _note_exif_left_out(_plan["jxl"], _plan, main_jxl, _fp)
            _plan0 = _patch_plans.get(0)
            _raw0 = (_plan0 is not None and not _patch_problem and not _plan0.get("rebuilt")
                     and os.path.normcase(str(_plan0["jxl"])) == os.path.normcase(str(main_jxl)))
            if not meta_ok:
                pass
            elif strategy != 'none':
                # Full metadata copy (order: preview already added above)
                if copy_metadata(main_jxl, write_path, tmp_dir,
                                 provenance_sources=[e[0] for e in page_entries],
                                 pixel_sum=_pixsum,
                                 reduced=_group_reduced_codes(
                                     page_entries, strategy, target_icc_path),
                                 raw_exif=_raw0,
                                 maker_note=bool(_raw0 and _plan0["mn0"] is not None),
                                 plain_note=bool(_raw0 and _plan0["plain"] is not None)) is False:
                    meta_ok = False
                cleanup_xmp_icc(write_path)
            elif _raw0:
                # None mode, the EXIF block patched in: ExifTool only for page
                # 0's maker note and a codestream orientation (#623).
                _cmd = _raw_exif_write_args(
                    _exiftool_source(main_jxl, tmp_dir) if (
                        _plan0["mn0"] is not None
                        or any("<" in a for a in _orientation_reset_args(main_jxl)))
                    else None, main_jxl, _plan0["mn0"] is not None)
                if _cmd:
                    r_exif = _run_exiftool_argfile(_cmd + [str(write_path)],
                                                   timeout=EXIFTOOL_TIMEOUT)
                    if r_exif.returncode != 0:
                        meta_ok = False
                        _err = _stderr_tail(r_exif.stderr or r_exif.stdout or "no output")
                        logger.error(f" METADATA COPY FAILED (None mode) | "
                                     f"{main_jxl.name} | {_err.strip()}")
            else:
                # Minimal metadata for None mode: EXIF only, no XMP/IPTC; its
                # EXIF block could not be read raw: copied tag by tag, as
                # before round 119 (no clean-up of Software/ImageDescription:
                # U-21, tifffile writes neither).
                _restored = _restored_tag_names(main_jxl, write_path)      # #698
                _exif_src = _exiftool_source(main_jxl, tmp_dir)          # '%' names: #550
                r_exif = _run_exiftool_argfile(
                    ["-overwrite_original", "-tagsfromfile", _exif_src,
                     "-exif:all#"] + [f"-{t}#" for t in _EXIF_UNSAFE_TIFF_TAGS]   # A-031
                    + _restored_tag_exclusions(_restored)
                    + [a for a in _orientation_reset_args(main_jxl)       # #623, #684
                       if a != _common._IFD1_CLEAR]                       # A-036
                    + [str(write_path)], timeout=EXIFTOOL_TIMEOUT
                )
                _exif_back = _restored_tag_exif_copy(_restored, _exif_src, write_path)
                if r_exif.returncode == 0 and _exif_back is not None:
                    _rb = _run_exiftool_argfile(_exif_back, timeout=EXIFTOOL_TIMEOUT)
                    if _rb.returncode != 0:
                        logger.warning(f"  >EXIF tags sharing a name with the restored "
                                       f"private tags were not copied ({_restored}) | "
                                       f"{write_path.name}")
                if r_exif.returncode != 0:
                    # Same rule as copy_metadata: a failed metadata copy is a
                    # per-file ERROR, so the delete gate keeps the source that
                    # holds the only copy of that EXIF.
                    meta_ok = False
                    _err = _stderr_tail(r_exif.stderr or r_exif.stdout or "no output")
                    logger.error(f" METADATA COPY FAILED (None mode) | "
                                 f"{main_jxl.name} | {_err.strip()}")
            if meta_ok:
                # Every maker note where it belongs, moved with its offsets --
                # never the same bytes pointing outside it (round 118's B-1).
                _mn_problem = (_patch_plain_notes(write_path, _patch_plans)
                               or _maker_notes_landed(write_path, _patch_plans))
                if _mn_problem:
                    meta_ok = False
                    logger.error(f"  METADATA COPY FAILED (the camera's maker note: "
                                 f"{_mn_problem}) | {main_jxl.name}")

            if meta_ok and strategy == 'none' and not _none_mark_there(write_path):
                meta_ok = False
                logger.error(f" METADATA COPY FAILED (None mode: the mark that says the TIFF "
                             f"is a reduced copy did not arrive) | {main_jxl.name}")

            # Validate EVERY successful output, not just mode-8 delete gates:
            # a tool returning 0 does not guarantee a well-formed file (disk
            # full, AV truncation). A corrupt output marked OK would be
            # skipped forever by the next smart-sync run.
            # (The except handler deletes it.)
            # Round 113 (U-05): read back whole and compared with the pixel
            # sum computed BEFORE the write — "it opens" is not "it holds what
            # was written" (tifffile pads a strip cut short with zeros). Every
            # strategy, 'none' included.
            _written_problem = _written_tiff_problem(write_path, _pixsum)
            if _written_problem:
                raise RuntimeError(f"output TIFF failed the integrity check "
                                   f"({_written_problem})")
            # Round 117 (U-29): what each page of the TIFF carries of its
            # JXL, tag by tag: one INFO line for the TIFF. Round 124 (D-5):
            # an unexpected difference raises (_MetadataMismatch: the handler
            # removes the TIFF, the group's error); one the route reports
            # holds the JXLs (the gate). A page the decoder rebuilt (A-026)
            # has no JXL; 'none' mode copies the EXIF alone on purpose.
            if meta_ok and strategy != 'none':
                _jxl_of = {(e[1], e[2]): e[0] for e in page_entries}
                _metadata_check(main_jxl, write_path, "jxl->tiff", name=final_path.name,
                                pairs=[(_jxl_of[(pa[1], pa[2])], write_path, 0, i)
                                       for i, pa in enumerate(page_arrays)
                                       if pa[1] not in _rebuilt_pos
                                       and (pa[1], pa[2]) in _jxl_of])

            if not meta_ok:
                # The pixels are fine, but the JXL holds metadata that did NOT
                # make it across — and the verdict must come BEFORE the
                # promotion below. A metadata-failed output promoted to the
                # final name carries a NEW mtime: the next smart-sync run then
                # classifies the group as SKIP (sync) and --delete-skipped
                # deletes the JXL, which is the only copy of the metadata that
                # was lost. Discard the fresh output instead: the pre-existing
                # TIFF (if any) keeps its OLD mtime, so the next run
                # reconverts and gets another chance, the status feeds the
                # delete gate (which fails closed on anything but
                # ok/overwrite), and the source is NOT deleted.
                if write_path != final_path:
                    try:
                        write_path.unlink(missing_ok=True)
                    except OSError:
                        pass
                n, total = next_count()
                logger.error(f"[{n}/{total}] ERROR | {main_jxl.name} | "
                             f"metadata copy failed (see above)")
                return str(main_jxl), "error", ("metadata copy failed — the fresh "
                                                "output was discarded and the source "
                                                "was NOT deleted")

            if _promote_local:
                _why = _common._landing_problem(_G, final_path)
                if _why:
                    raise RuntimeError(f"REFUSED to write {final_path.name}: {_why}")
                if _output_changed_since_judged(final_path):
                    try:
                        write_path.unlink()
                    except OSError:
                        pass
                    n, total = next_count()
                    logger.warning(f"[{n}/{total}] KEEP ({_CHANGED_WHILE_DECODING}) | "
                                   f"{main_jxl.name}")
                    _note_kept_line(main_jxl, f"[{n}/{total}] KEEP ({_CHANGED_WHILE_DECODING}) | "
                                   f"{main_jxl.name}")
                    return str(main_jxl), "refused", str(final_path)
                # Atomic same-folder swap (see the _promote_local note above):
                # a partial never carries the final name. A failure raises
                # into the error handler, which deletes the temp. Only a
                # verified output whose metadata crossed whole reaches this.
                os.replace(str(write_path), str(final_path))
                _note_written(final_path)

            # With staging, said when the new TIFF is in staging: the final
            # one is replaced when its folder leaves staging (as the
            # transcoder says it for an export).
            if _replaces_edited:
                logger.warning(f"replaced an edited TIFF: {final_path.name} (its pixels were "
                               f"changed after it was decoded)")
                _EDITED_REPLACED.append(str(final_path))
            elif _replaces_unchecked:
                logger.warning(f"replaced a TIFF whose pixel record could not be checked: "
                               f"{final_path.name} ({_replaces_unchecked})")
            n, total = next_count()
            status = "overwrite" if overwritten else "ok"
            thumb_count = sum(1 for _, _, is_thumb, _, _, _, _ in page_entries if is_thumb)
            real_count = len(page_entries) - thumb_count
            detail = f"{real_count} page(s)"
            if thumb_count:
                detail += f", {thumb_count} thumbnail(s)"
            if _rebuilt:
                detail += f", {len(_rebuilt)} thumbnail(s) rebuilt"
            logger.info(f"[{n}/{total}] {status.upper()} | {main_jxl.name} ({detail})")
            # Round 113: what the delete gate proves the final TIFF against.
            _note_written_pixsum(final_path, _pixsum)
            return str(main_jxl), status, str(final_path)

        except Exception as e:
            # Remove any partial output produced by THIS run so the next
            # smart-sync run does not mistake it for a fresh, up-to-date TIFF
            # and skip it forever. The delete only touches this run's own
            # write: a pre-existing final is never written to (the uuid ".tmp"
            # + atomic os.replace do that — see the note above), so the final
            # name is preserved by construction on any failure.
            if write_path != final_path:
                try:
                    write_path.unlink(missing_ok=True)
                except OSError:
                    pass
            # Was the disk the real cause? djxl exits 0 while writing a
            # truncated file when the volume is full, so this arrives as a
            # decode/verify failure with nothing pointing at the drive.
            #
            # The size passed is the SOURCE group's, which for a decode is a
            # lower bound on the TIFF about to be written (a TIFF is several
            # times its JXL). So this reliably catches a volume that is truly
            # full and may miss one that is merely tight — it never reports a
            # healthy disk as full, which is the direction that matters.
            _need = 0
            for _entry in page_entries:
                try:
                    _need += Path(_entry[0]).stat().st_size
                except (OSError, IndexError):
                    pass
            _abort_if_disk_full(write_path.parent, _need)

            n, total = next_count()
            logger.error(f"[{n}/{total}] ERROR | {main_jxl.name} | {e}")
            return str(main_jxl), "error", str(e)

@_holds_staging
def process_group(group_tasks, workers, target_icc=None):
    """Process a group of tasks in parallel.

    Each task is a dict with keys:
      - type: 'multi'
      - main_jxl: Path to the main JXL
      - entries: list of (jxl_path, page_idx, is_thumbnail, icc_inherited, subfiletype, grayscale, depth)
      - final_tiff: Path to final TIFF destination

    Called ONCE with every planned task. It used to be called once per output
    FOLDER, which throttled the whole run: a folder holding fewer tasks than
    `workers` could never fill the pool, and the pool drained at every folder
    boundary. Modes 3/5/6/7 create one output folder per shoot, so on a photo
    library that turned N workers into roughly one — the same defect the
    encoder measured at 10s vs 33s on eight real 45 MP files.

    The staging move stays per-folder and still runs in bulk: each folder's
    outputs move as soon as that folder's last task finishes, so staging holds
    only the folders still in flight rather than the entire batch.
    """
    use_staging = TEMP2_DIR is not None
    staging_dir = Path(TEMP2_DIR) if use_staging else None

    if use_staging:
        staging_dir.mkdir(parents=True, exist_ok=True)
    _judged_outputs.clear()
    _written_outputs.clear()
    with _written_pixsums_lock:
        _written_pixsums.clear()

    tasks = []
    for task in group_tasks:
        main_jxl = task["main_jxl"]
        final_tiff = task["final_tiff"]
        if use_staging:
            write_tiff_path = staging_dir / f"{uuid.uuid4().hex}_{main_jxl.stem}.tif"
        else:
            write_tiff_path = final_tiff
        tasks.append({
            "main_jxl": main_jxl,
            "entries": task["entries"],
            "ignored_thumbs": task.get("ignored_thumbs", []),
            "write_path": write_tiff_path,
            "final_tiff": final_tiff,
        })

    moved_finals = set()
    changed_at_move = set()      # main JXLs whose destination changed (#560)
    failed_moves = set()         # main JXLs whose move out of staging failed (#624)
    missing_staged = {}          # main JXL -> "absent"/"unreadable" (U-27)

    def _move_dest_from_staging(dest_tasks, status_map):
        """Bulk-move one destination folder's outputs out of staging."""
        moved = 0
        for task in dest_tasks:
            main_jxl = task["main_jxl"]
            write_path = task["write_path"]
            final_tiff = task["final_tiff"]
            status = status_map.get(str(main_jxl), "error")
            if status not in ("ok", "overwrite"):
                # "aborted" is as silent as "skipped": nothing was
                # written, and one line per never-attempted file is
                # the wall of noise the abort exists to prevent.
                if status not in ("skipped", "aborted", "refused"):
                    if _path_state(write_path) != _PATH_ABSENT:
                        logger.warning(f"  KEEP in staging ({status}) | {write_path.name}")
                    else:
                        # Partial output was already discarded by the error handler
                        logger.warning(f"  Partial output discarded ({status}) | {main_jxl.name}")
                continue
            _staged = _path_state(write_path)
            if _staged != _PATH_PRESENT:
                # Round 122 (U-27): an ERROR, never a quiet KEEP counted as
                # success -- nothing reached the folder.
                missing_staged[str(main_jxl)] = _staged
                logger.error(f"  STAGING FILE MISSING, nothing moved | {write_path.name} -> "
                             f"{final_tiff} | the staged file is {_staged}")
                continue
            if _output_changed_since_judged(final_tiff):
                # Not moved; reported as refused once the pool is done, like
                # the same check without staging. The decode can be made again.
                try:
                    write_path.unlink()
                except OSError:
                    pass
                logger.warning(f"  KEEP ({_CHANGED_WHILE_DECODING}) | {main_jxl.name}")
                changed_at_move.add(str(main_jxl))
                continue
            # A locked/readonly destination must not abort the whole batch:
            # the file stays in staging and is logged for manual recovery.
            # The final name is judged again after the copy (A-018).
            if _promote_from_staging(write_path, final_tiff, _judged_change_reason):
                moved += 1
                moved_finals.add(os.path.normcase(str(final_tiff)))
                _note_written(final_tiff)
            else:
                failed_moves.add(str(main_jxl))
        if moved:
            logger.info(f" >Moved {moved} file(s) from staging to "
                        f"{dest_tasks[0]['final_tiff'].parent}")

    # Per-destination bookkeeping so a folder can be flushed the moment its last
    # task lands, instead of stalling the pool at every folder boundary.
    tasks_by_dest = {}
    pending_by_dest = {}
    for task in tasks:
        dest = task["final_tiff"].parent
        tasks_by_dest.setdefault(dest, []).append(task)
        pending_by_dest[dest] = pending_by_dest.get(dest, 0) + 1

    results = []
    status_map = {}
    for _task in tasks:
        for _e in _task["entries"]:
            _record_source_identity(_e[0])      # X2: before anything reads it
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {}
        for task in tasks:
            fut = ex.submit(
                convert_multipage_jxl_group,
                task["main_jxl"],
                task["entries"],
                task["write_path"],
                task["final_tiff"],
                target_icc,
            )
            futures[fut] = task
        for fut in _as_completed(futures):
            task = futures[fut]
            try:
                result = fut.result()
            except Exception as e:
                # An exception escaped convert_multipage_jxl_group entirely
                # (e.g. temp-dir failure). One bad group must not kill the run.
                n, total = next_count()
                logger.error(f"[{n}/{total}] ERROR | {task['main_jxl'].name} | {e}")
                result = (str(task["main_jxl"]), "error", str(e))
            results.append(result)
            status_map[result[0]] = result[1]

            # Flush this destination folder once every one of its tasks is done.
            # Runs on the main thread (inside the as_completed loop), so no two
            # moves ever race for the same file.
            dest = task["final_tiff"].parent
            pending_by_dest[dest] -= 1
            if use_staging and pending_by_dest[dest] == 0:
                _move_dest_from_staging(tasks_by_dest[dest], status_map)
    if changed_at_move:
        results = [(r[0], "refused", r[2] if len(r) > 2 else "")
                   if r[0] in changed_at_move else r for r in results]
    if failed_moves:
        # #624: an output that did not reach its folder is an error, not "ok".
        results = [(r[0], "error",
                    f"MOVE FAILED: {Path(r[2]).name if len(r) > 2 else r[0]} did not "
                    f"reach its folder cleanly (MOVE FAILED above says what the folder "
                    f"holds now) — the source is kept")
                   if r[0] in failed_moves else r for r in results]
    if missing_staged:
        # Round 122 (U-27): counted as an error like a failed move.
        results = [(r[0], "error",
                    f"STAGING FILE MISSING: the staged TIFF of "
                    f"{Path(r[0]).name} was {missing_staged[r[0]]} when its folder "
                    f"left staging -- nothing reached the folder and the source is kept")
                   if r[0] in missing_staged else r for r in results]

    # Any mode, not just 8: the mode decides where the TIFF lands, deleting the
    # source JXL is a separate opt-in. Every gate below certifies THIS run's
    # output at its FINAL path, which is mode-independent, and
    # _abort_on_duplicate_outputs (run in every mode, before the first write)
    # is what stops two sources from being spent on one output.
    if DELETE_SOURCE:
        _delete_decoded_sources(results, tasks, moved_finals, use_staging)
    # Only the gate above reads it (A-015): a serve job leaves nothing behind.
    _written_outputs.clear()
    with _written_pixsums_lock:
        _written_pixsums.clear()

    return results


def _unlink_group_whole(entries, unlink_one) -> None:
    """Run unlink_one on every entry of ONE group, a Ctrl+C pressed meanwhile
    waiting until the group is done (rc8, Fable's C3: a second press raised
    between two deletes — page 0 gone, pages 1-2 left — and every later
    deleting run refused the group as "the marker of a DIFFERENT JXL"). The
    presses are then handed to the run's own handler in order: a first one
    latches the abort (no other group is deleted), a second one raises. Only
    in the main thread (where handlers live); elsewhere as before
    (_run_with_ctrl_c_held, common)."""
    _common._run_with_ctrl_c_held(
        lambda: [unlink_one(e) for e in entries],
        on_deferred=lambda: logger.warning(
            "  Ctrl+C waited until this group's deletes were done"))


def _tagbox_why(jxl_path):
    """None when the JXL's tag box and its jxlphoto-tagbox mark agree
    (_common._tagbox_state), else why not: the tokens of this run's marker
    batch when it answered for the file, else read here (cannot be read = a
    reason)."""
    toks = _tagbox_tokens_by_jxl.get(os.path.normcase(str(jxl_path)))
    if toks is None:
        return _common._tagbox_mark_problem(_G, jxl_path)
    return _common._tagbox_state(jxl_path, toks)


def _tag_box_not_in_tiff(jxl_path, tiff_path, pages=None):
    """Round 123 (U-17): why the TIFF does not hold the tags of the JXL's
    tag box as they are (same type, count and bytes, _common._tagbox_problem)
    on the JXL's OWN page (the checker's N-5): `pages`, the page(s) that
    page can be in the TIFF -- the one this run wrote it into
    (_tagbox_file_page) is the only one when it is known --, or None -- None
    too for a JXL without a tag box or mark. A box, a mark that does not
    agree with it (_tagbox_why) or a TIFF that cannot be read is a reason."""
    why = _tagbox_why(jxl_path)
    if why:
        return why
    try:
        recs = _common._tagbox_records(jxl_path)
    except _common._TagBoxError as e:
        return f"its tag box cannot be read ({e})"
    if not recs:
        return None
    known = _tagbox_file_page.get(os.path.normcase(str(jxl_path)))
    if known is not None:
        pages = [known]
    first = None
    for k in dict.fromkeys(pages or [0]):
        why = _common._tagbox_problem(tiff_path, k, jxl_path)
        if why is None:
            return None
        first = first or why
    return f"its page of the TIFF does not hold the tags of its tag box as they are ({first})"


def _existing_tiff_pages(entries, tiff_path):
    """The page of an existing TIFF that holds each of its group's JXLs
    (B-1 of round 124's check: the gate judged page 0 only), as
    [(jxl, page)], or None when that cannot be told. The pages are laid out
    as process_group writes them: the JXLs by page index, plus the thumbnail
    pages rebuilt from their records (_rebuild_dropped_pages, a record
    before the main page or on a taken index right after the main page). A
    layout whose page count is not the TIFF's -- a record the decoder could
    not rebuild, a TIFF written otherwise -- falls back to the JXLs alone in
    order when that count matches, else None (the caller keeps the JXLs)."""
    try:
        with tifffile.TiffFile(str(tiff_path)) as tif:
            n = len(tif.pages)
    except Exception:
        return None
    ordered = sorted(entries, key=lambda e: (e[1], bool(e[2])))
    layout = [(e[1], e) for e in ordered]
    recs = []
    if str(THUMBNAIL_HANDLING).lower() != "ignore":
        for e in ordered:
            recs += _dropped_pages_by_jxl.get(os.path.normcase(str(e[0])), [])
    main = next((e for e in ordered if not e[2]), None)
    if recs and main is not None:
        used, after = {e[1] for e in ordered}, 0
        for rec in sorted(set(recs)):
            pos = rec[0]
            if pos <= main[1] or pos in used:
                after += 1
                pos = main[1] + after / 100.0
            layout.append((pos, None))
            used.add(pos)
    layout.sort(key=lambda x: x[0])
    if len(layout) == n or (len(entries) == 1 and n == 2 and not recs):
        # (one page and the decoder's JPEG preview as page 1)
        return [(e[0], i) for i, (_pos, e) in enumerate(layout) if e is not None]
    if len(ordered) == n:
        return [(e[0], i) for i, e in enumerate(ordered)]
    return None


def _delete_decoded_sources(results, tasks, moved_finals, use_staging):
    """The delete gate of process_group, moved here unchanged (refactor plan 261113, A2)."""
    deleted = 0
    deleted_skipped = 0
    # Map status by main_jxl path — results arrive in completion order
    # (as_completed), NOT submission order, so a positional zip with `tasks`
    # would cross statuses under concurrency and could delete sources of
    # failed conversions. Key explicitly on the returned identifier.
    status_by_main = {r[0]: r[1] for r in results}
    # (Round 43, D-2 — the recompressor's #419 fix, ported) A skipped
    # source is certified by the PRE-EXISTING OUTPUT's provenance
    # markers MATCHING these sources, never by marker presence. The
    # classifications above stay as they are; the gate reads the markers
    # of every skipped output in ONE batched call and demands
    # _provenance_ok — an unrelated photo's TIFF (marker-carrying or
    # marker-less) can no longer certify the deletion of these JXLs.
    _skip_finals = [task["final_tiff"] for task in tasks
                    if DELETE_SKIPPED
                    and status_by_main.get(str(task["main_jxl"])) == "skipped"]
    _skip_marks = (_read_source_markers_batch(_skip_finals)
                   if _skip_finals else {})
    for task in tasks:
        status = status_by_main.get(str(task["main_jxl"]), "error")
        if _interrupted() and (status in ("ok", "overwrite")
                               or (DELETE_SKIPPED and status == "skipped")):
            # #702 (review S2): no source is deleted after a Ctrl+C.
            _delete_stats["kept"] += (len(task["entries"])
                                      + len(task.get("ignored_thumbs", [])))
            logger.warning(f" KEEP (interrupted with Ctrl+C) | {task['main_jxl'].name}")
            _note_kept_line(task["main_jxl"], f" KEEP (interrupted with Ctrl+C) | {task['main_jxl'].name}")
            continue
        # A skip is admitted only with DELETE_SKIPPED, and only so the
        # checks below can judge it on the FILE — never on the timestamp
        # that produced the skip (see the DELETE_SKIPPED note).
        was_skipped = status == "skipped"
        if status not in ("ok", "overwrite") and not (DELETE_SKIPPED and was_skipped):
            if was_skipped and not DELETE_SKIPPED:
                logger.debug(f" KEEP (output already exists; --delete-skipped covers "
                             f"these) | {task['main_jxl'].name}")
            continue
        final_tiff = task["final_tiff"]
        if _path_state(final_tiff) != _PATH_PRESENT:
            _delete_stats["kept"] += (len(task["entries"])
                                      + len(task.get("ignored_thumbs", [])))
            logger.warning(f" KEEP (final output missing) | {task['main_jxl'].name}")
            _note_kept_line(task["main_jxl"], f" KEEP (final output missing) | {task['main_jxl'].name}")
            continue
        # A staged output whose move FAILED leaves a stale pre-existing
        # TIFF at the final path: it passes exists()+integrity below, but
        # it is not the file this run verified and delivered. Without this
        # check the gate would certify the old file and delete the JXLs
        # while the fresh output sits in staging under a UUID name.
        #
        # A SKIPPED group is the one legitimate exception: nothing was
        # written, so nothing was staged, so it can never appear in
        # moved_finals. Without this exemption the flag would look like it
        # worked and silently delete nothing whenever staging is configured.
        if (use_staging and not was_skipped
                and os.path.normcase(str(final_tiff)) not in moved_finals):
            _delete_stats["kept"] += (len(task["entries"])
                                      + len(task.get("ignored_thumbs", [])))
            logger.warning(f" KEEP (output never left staging) | {task['main_jxl'].name}")
            _note_kept_line(task["main_jxl"], f" KEEP (output never left staging) | {task['main_jxl'].name}")
            continue
        # Round 113 (U-05): a TIFF this run wrote vouches for the deletion only
        # when it holds, read back now, the very pixels the worker wrote there
        # (its record in _written_pixsums, by this FINAL path; none = KEEP). A
        # skipped TIFF is proven below by its own jxlphoto-pixsum.
        _gate_problem = (None if was_skipped
                         else _written_tiff_problem(final_tiff,
                                                    _written_pixsum(final_tiff)))
        if _gate_problem:
            _delete_stats["kept"] += (len(task["entries"])
                                      + len(task.get("ignored_thumbs", [])))
            logger.warning(f" KEEP (TIFF failed integrity check) | "
                           f"{task['main_jxl'].name} | {_gate_problem}")
            _note_kept_line(task["main_jxl"], f" KEEP (TIFF failed integrity check) | "
                           f"{task['main_jxl'].name} | {_gate_problem}")
            continue
        if was_skipped and not _verify_tiff_integrity(final_tiff):
            _delete_stats["kept"] += (len(task["entries"])
                                      + len(task.get("ignored_thumbs", [])))
            logger.warning(f" KEEP (TIFF failed integrity check) | {task['main_jxl'].name}")
            _note_kept_line(task["main_jxl"], f" KEEP (TIFF failed integrity check) | {task['main_jxl'].name}")
            continue
        # #617: the TIFF on the disk, not only in the OS cache, before the
        # irreversible delete.
        if not _flush_to_disk(final_tiff):
            _delete_stats["kept"] += (len(task["entries"])
                                      + len(task.get("ignored_thumbs", [])))
            logger.warning(f" KEEP (TIFF could not be flushed to disk) | "
                           f"{task['main_jxl'].name}")
            _note_kept_line(task["main_jxl"], f" KEEP (TIFF could not be flushed to disk) | "
                           f"{task['main_jxl'].name}")
            continue
        # A SKIPPED source is judged on the FILE — and the MATCH, not the
        # presence, of the marker is what says whose decode this TIFF is.
        # The skip decision itself is a timestamp comparison
        # (convert_multipage_jxl_group checks presence in both branches,
        # but this gate is the last line of defence): a TIFF that carries
        # a marker pointing at DIFFERENT sources — or no marker at all,
        # or an unreadable one — must never certify a deletion, no
        # matter how fresh its mtime looks. Fail closed: keep the sources.
        # A matching PATH is not enough either: a JXL replaced in place
        # by an older-dated different file still matches it, and the
        # stale TIFF deleted the new JXL — its srcsum must match too.
        if was_skipped:
            _skip_info = (_skip_marks.get(str(final_tiff))
                          or {"src": None, "srcsum": None})
            _skip_srcs = [e[0] for e in task["entries"]]
            if (_provenance_ok(_skip_info, _skip_srcs, PROVENANCE_CHECK)
                    and not _provenance_proves_archive(_skip_info, _skip_srcs,
                                                       PROVENANCE_CHECK)):
                _delete_stats["kept"] += (len(task["entries"])
                                          + len(task.get("ignored_thumbs", [])))
                logger.warning(
                    f" KEPT {len(task['entries'])} source(s) | "
                    f"{task['main_jxl'].name} | "
                    f"the existing {final_tiff.name} was decoded from an "
                    f"EARLIER version of these sources (their bytes no "
                    f"longer match its jxlphoto-srcsum) — it cannot prove "
                    f"the sources are archived; re-decode with --overwrite")
                _note_kept_line(task["main_jxl"], f" KEPT {len(task['entries'])} source(s) | "
                    f"{task['main_jxl'].name} | "
                    f"the existing {final_tiff.name} was decoded from an "
                    f"EARLIER version of these sources (their bytes no "
                    f"longer match its jxlphoto-srcsum) — it cannot prove "
                    f"the sources are archived; re-decode with --overwrite")
                continue
            if not _provenance_ok(_skip_info, _skip_srcs, PROVENANCE_CHECK):
                _delete_stats["kept"] += (len(task["entries"])
                                          + len(task.get("ignored_thumbs", [])))
                logger.warning(
                    f" KEPT {len(task['entries'])} source(s) | "
                    f"{task['main_jxl'].name} | "
                    f"the existing {final_tiff.name} carries no jxlphoto-src "
                    f"marker MATCHING these sources, so it is not their "
                    f"decode — it cannot prove the sources are archived"
                    + ("" if PROVENANCE_CHECK == "content" else
                       "; if these sources MOVED, re-run with "
                       "--provenance content"))
                _note_kept_line(task["main_jxl"], f" KEPT {len(task['entries'])} source(s) | "
                    f"{task['main_jxl'].name} | "
                    f"the existing {final_tiff.name} carries no jxlphoto-src "
                    f"marker MATCHING these sources, so it is not their "
                    f"decode — it cannot prove the sources are archived"
                    + ("" if PROVENANCE_CHECK == "content" else
                       "; if these sources MOVED, re-run with "
                       "--provenance content"))
                continue
            # The marker survives a retouch: a TIFF edited since the
            # decode is no longer a copy of these JXLs (D5); one without a
            # pixel record cannot prove it was not edited (A-004).
            _edited = _decoded_tiff_edited(final_tiff, for_delete=True)
            if _edited:
                _delete_stats["kept"] += (len(task["entries"])
                                          + len(task.get("ignored_thumbs", [])))
                logger.warning(
                    f" KEPT {len(task['entries'])} source(s) | "
                    f"{task['main_jxl'].name} | the existing "
                    f"{final_tiff.name} {_edited}, so it cannot prove the "
                    f"sources are archived")
                _note_kept_line(task["main_jxl"], f" KEPT {len(task['entries'])} source(s) | "
                    f"{task['main_jxl'].name} | the existing "
                    f"{final_tiff.name} {_edited}, so it cannot prove the "
                    f"sources are archived")
                continue
            # A-003: a reduced decode an EARLIER run wrote (--depth 8,
            # --matrix, --basic, an A2B approximation) is ours by its marker
            # and untouched, but it is not a copy of the master.
            _reduced = _skipped_tiff_reduced(final_tiff, task["entries"])
            if _reduced:
                _delete_stats["kept"] += (len(task["entries"])
                                          + len(task.get("ignored_thumbs", [])))
                logger.warning(
                    f" KEPT {len(task['entries'])} source(s) | "
                    f"{task['main_jxl'].name} | the existing "
                    f"{final_tiff.name} {_reduced}, so it cannot prove the "
                    f"sources are archived")
                _note_kept_line(task["main_jxl"], f" KEPT {len(task['entries'])} source(s) | "
                    f"{task['main_jxl'].name} | the existing "
                    f"{final_tiff.name} {_reduced}, so it cannot prove the "
                    f"sources are archived")
                continue
        # Pages of this group were not in the run. Every check above passes
        # — the single-page TIFF written is valid and complete — so this is
        # the only place that can stop the deletion. Fail closed: a page
        # that exists only in the source must keep the source alive.
        _why_kind = _incomplete_groups.get(os.path.normcase(str(task["main_jxl"])))
        if _why_kind and not ALLOW_INCOMPLETE_GROUPS:
            # Count the JXLs actually preserved, not 1: the whole point of
            # this KEEP is that N sources survive.
            _delete_stats["kept"] += (len(task["entries"])
                                      + len(task.get("ignored_thumbs", [])))
            _tail = ("the markers disagree about the size of the split, so nothing "
                     "here proves this TIFF is complete"
                     if _why_kind == "inconsistent" else
                     "re-run against the folder holding every page of the split, or "
                     "pass --allow-incomplete-groups if the missing page is gone "
                     "for good")
            logger.warning(
                f" KEEP (incomplete multi-page group) | {task['main_jxl'].name} | "
                f"{_tail}")
            _note_kept_line(task["main_jxl"], f" KEEP (incomplete multi-page group) | {task['main_jxl'].name} | "
                f"{_tail}")
            continue
        # A multipage-marker read that FAILED this run (exiftool timeout,
        # crash, rc≠0) leaves the affected files standing at the standalone
        # defaults — the safe fallback for DECODING a page, and exactly
        # what splits a marked multi-page group into one-page groups whose
        # TIFFs pass every integrity check below. No downstream check can
        # then tell that the other pages only exist in the JXLs about to be
        # removed. Same fail-closed recipe as _incomplete_groups (and as
        # the recompressor's mpg_complete=False, round 38): retain every
        # source of an affected group for THIS run. Not overridable —
        # --allow-incomplete-groups speaks to archive state, not to a
        # broken exiftool.
        _unread = [e[0] for e in task["entries"]
                   if os.path.normcase(str(e[0])) in _mpg_marker_failures]
        if _unread:
            _delete_stats["kept"] += (len(task["entries"])
                                      + len(task.get("ignored_thumbs", [])))
            logger.warning(
                f" KEPT {len(task['entries'])} source(s) | {task['main_jxl'].name} | "
                f"the multipage markers of "
                f"{', '.join(p.name for p in _unread)} could not be read this "
                f"run, so this group cannot be proven complete — nothing is "
                f"deleted; fix the exiftool failure and re-run")
            _note_kept_line(task["main_jxl"], f" KEPT {len(task['entries'])} source(s) | {task['main_jxl'].name} | "
                f"the multipage markers of "
                f"{', '.join(p.name for p in _unread)} could not be read this "
                f"run, so this group cannot be proven complete — nothing is "
                f"deleted; fix the exiftool failure and re-run")
            continue
        # Delete only the sources whose pixels actually made it into the
        # TIFF. Thumbnails excluded by --thumbnail-handling ignore are NOT
        # in the output, so deleting them destroys data the user never got
        # back — "don't put it in the TIFF" is not "erase it". They are
        # kept and reported instead; the cost is a skip-forever
        # thumbnail-only group on later runs, which is noisy but harmless.
        # Matrix mode decodes through PPM (RGB, no alpha). Whether a source
        # carried alpha cannot be proven without a second decode, so no
        # source of a matrix run is deleted: the gate's rule is that only
        # sources whose pixels all reached the TIFF may go, and matrix
        # cannot prove that. Fail closed, like ignored thumbnails.
        if USE_MATRIX_MODE:
            _delete_stats["kept"] += (len(task["entries"])
                                      + len(task.get("ignored_thumbs", [])))
            logger.warning(
                f" KEPT {len(task['entries'])} source(s) | {task['main_jxl'].name} | "
                f"--matrix decodes through PPM and cannot prove alpha was not "
                f"dropped; use roundtrip/basic mode to delete them")
            _note_kept_line(task["main_jxl"], f" KEPT {len(task['entries'])} source(s) | {task['main_jxl'].name} | "
                f"--matrix decodes through PPM and cannot prove alpha was not "
                f"dropped; use roundtrip/basic mode to delete them")
            continue
        # #622: a float, deeper-than-16-bit or animated JXL is not fully in
        # the TIFF (16-bit integers, first frame). jxlinfo and the header
        # read in Python; neither answering is "cannot tell" = keep (A-009,
        # the owner's decision #4).
        _red = None
        for _e in task["entries"]:
            _why_red = _integer_decode_keep_reason(_e[0], frames_kept=False)
            if _why_red:
                _red = (_e[0], _why_red)
                break
        if _red:
            _delete_stats["kept"] += (len(task["entries"])
                                      + len(task.get("ignored_thumbs", [])))
            logger.warning(
                f" KEPT {len(task['entries'])} source(s) | {task['main_jxl'].name} | "
                + (f"{_red[0].name}: {_red[1]}, so the JXL stays the archive"
                   if _red[1] == _INTEGER_DECODE_UNKNOWN else
                   f"{_red[0].name} holds {_red[1]}: the TIFF is not a full copy of "
                   f"it, so the JXL stays the archive"))
            _note_kept_line(task["main_jxl"], f" KEPT {len(task['entries'])} source(s) | {task['main_jxl'].name} | "
                + (f"{_red[0].name}: {_red[1]}, so the JXL stays the archive"
                   if _red[1] == _INTEGER_DECODE_UNKNOWN else
                   f"{_red[0].name} holds {_red[1]}: the TIFF is not a full copy of "
                   f"it, so the JXL stays the archive"))
            continue
        # #745 (rc7, the review's M1): a lossless JPEG archive (a jbrd box)
        # holds the original JPEG's bytes — and whatever follows its image
        # (an MPO preview, an HDR gain map) — which no TIFF of its pixels
        # holds: only the transcoder's bit-exact recovery deletes it (#692,
        # #733). A box that cannot be read is "cannot tell": kept too.
        _arch = None
        for _e in task["entries"]:
            _jb = _jbrd_box_state(_e[0])
            if _jb is not False:
                _arch = (_e[0], "a lossless JPEG archive" if _jb else
                         "a file whose JPEG-archive box could not be read")
                break
        if not _arch:
            # Round 115 (U-04): a JXL whose codestream is not the one its
            # integrity record names is not what the TIFF was decoded from
            # (or cannot be checked): the TIFF proves nothing about it.
            for _e in task["entries"]:
                _cs_why = _codesum_why(_e[0])
                if _cs_why:
                    _delete_stats["kept"] += (len(task["entries"])
                                              + len(task.get("ignored_thumbs", [])))
                    logger.warning(
                        f" KEPT {len(task['entries'])} source(s) | "
                        f"{task['main_jxl'].name} | {_e[0].name}: {_cs_why}")
                    _note_kept_line(task["main_jxl"], f" KEPT {len(task['entries'])} source(s) | "
                        f"{task['main_jxl'].name} | {_e[0].name}: {_cs_why}")
                    _arch = (_e[0], None)
                    break
            if _arch:
                continue
        if _arch:
            _delete_stats["kept"] += (len(task["entries"])
                                      + len(task.get("ignored_thumbs", [])))
            logger.warning(
                f" KEPT {len(task['entries'])} source(s) | {task['main_jxl'].name} | "
                f"{_arch[0].name} is {_arch[1]}: a TIFF of its pixels leaves out the "
                f"original JPEG's bytes — only the transcoder's bit-exact recovery "
                f"(--force-transcode --decode) deletes it")
            _note_kept_line(task["main_jxl"], f" KEPT {len(task['entries'])} source(s) | {task['main_jxl'].name} | "
                f"{_arch[0].name} is {_arch[1]}: a TIFF of its pixels leaves out the "
                f"original JPEG's bytes — only the transcoder's bit-exact recovery "
                f"(--force-transcode --decode) deletes it")
            continue
        # Round 123 (U-17, the owner's D-9 b): a JXL whose tag box holds a
        # TIFF page's large tags goes only when the TIFF holds them back as
        # they are (a TIFF decoded before the box, or one edited since, does
        # not vouch for it).
        _box = None
        _ranked = sorted(task["entries"], key=lambda e: (e[1], bool(e[2])))
        for _e in task["entries"]:
            # The entry's page: where this run wrote it (_tagbox_file_page),
            # else (a TIFF left as it was) its page index or its rank among
            # the group's pages -- never any other page (N-5).
            _box_why = _tag_box_not_in_tiff(
                _e[0], task["final_tiff"], pages=[_e[1], _ranked.index(_e)])
            if _box_why:
                _box = (_e[0], _box_why)
                break
        if _box:
            _delete_stats["kept"] += (len(task["entries"])
                                      + len(task.get("ignored_thumbs", [])))
            logger.warning(
                f" KEPT {len(task['entries'])} source(s) | {task['main_jxl'].name} | "
                f"{_box[0].name}: {_box[1]}, so the JXL stays the archive")
            _note_kept_line(task["main_jxl"], f" KEPT {len(task['entries'])} source(s) | {task['main_jxl'].name} | "
                f"{_box[0].name}: {_box[1]}, so the JXL stays the archive")
            continue
        # Round 124 (D-5): what the TIFF carries of its JXLs' metadata. A
        # page this run wrote that left out what jxl->tiff cannot carry
        # holds its JXLs (the reported verdict of the decode); an existing
        # TIFF (--delete-skipped) is checked here as it is, EVERY page
        # against its own JXL (B-1 of round 124's check: page 0 alone let a
        # later page's loss through; _metadata_judge: never the run's
        # error, this run did not write it).
        _meta_why = _metadata_keep_reason(*[e[0] for e in task["entries"]])
        if not _meta_why and was_skipped:
            _where = _existing_tiff_pages(task["entries"], final_tiff)
            if _where is None:
                _meta_why = (f"the existing {final_tiff.name}: which of its pages holds "
                             f"each JXL cannot be told, so its metadata cannot be "
                             f"compared")
            else:
                _verdict = _metadata_judge(task["main_jxl"], final_tiff, "jxl->tiff",
                                           pairs=[(j, final_tiff, 0, k) for j, k in _where],
                                           name=final_tiff.name)
                if _verdict:
                    _meta_why = (f"the existing {final_tiff.name}: metadata "
                                 f"{_verdict[0]}: {_verdict[1]}")
        if _meta_why:
            _delete_stats["kept"] += (len(task["entries"])
                                      + len(task.get("ignored_thumbs", [])))
            logger.warning(
                f" KEPT {len(task['entries'])} source(s) | {task['main_jxl'].name} | "
                f"the TIFF leaves metadata out: {_meta_why}, so the JXL stays the archive")
            _note_kept_line(task["main_jxl"], f" KEPT {len(task['entries'])} source(s) | {task['main_jxl'].name} | "
                f"the TIFF leaves metadata out: {_meta_why}, so the JXL stays the archive")
            continue
        # D2 (2026-10-08 audit): a decode the user degraded on purpose
        # (--depth 8 from 16 bits, --basic dropping the XMP profile) is a
        # derivative, and a derivative never deletes its master.
        _degr = [(e[0], _degraded_decodes[os.path.normcase(str(e[0]))])
                 for e in task["entries"]
                 if os.path.normcase(str(e[0])) in _degraded_decodes]
        if _degr:
            _delete_stats["kept"] += (len(task["entries"])
                                      + len(task.get("ignored_thumbs", [])))
            logger.warning(
                f" KEPT {len(task['entries'])} source(s) | {task['main_jxl'].name} | "
                f"the TIFF is a degraded copy ({_degr[0][1]}), not the master — "
                f"decode without that option to delete the JXL")
            _note_kept_line(task["main_jxl"], f" KEPT {len(task['entries'])} source(s) | {task['main_jxl'].name} | "
                f"the TIFF is a degraded copy ({_degr[0][1]}), not the master — "
                f"decode without that option to delete the JXL")
            continue
        # R1 (2026-10-08 audit): a page decoded by CONVERTING into an
        # A2B-only profile is an approximation, not a copy of the master.
        _approx = [e[0] for e in task["entries"]
                   if os.path.normcase(str(e[0])) in _unfaithful_decodes]
        if _approx:
            _delete_stats["kept"] += (len(task["entries"])
                                      + len(task.get("ignored_thumbs", [])))
            logger.warning(
                f" KEPT {len(task['entries'])} source(s) | {task['main_jxl'].name} | "
                f"{', '.join(p.name for p in _approx)} store(s) a scanner "
                f"profile (no B2A table) as a lossy ICC blob: the TIFF's colours "
                f"are an approximation, so the JXL stays the archive")
            _note_kept_line(task["main_jxl"], f" KEPT {len(task['entries'])} source(s) | {task['main_jxl'].name} | "
                f"{', '.join(p.name for p in _approx)} store(s) a scanner "
                f"profile (no B2A table) as a lossy ICC blob: the TIFF's colours "
                f"are an approximation, so the JXL stays the archive")
            continue
        _orphan_thumbs = list(task.get("ignored_thumbs", []))
        if _orphan_thumbs:
            _delete_stats["kept"] += len(_orphan_thumbs)
            logger.warning(
                f" KEPT {len(_orphan_thumbs)} ignored thumbnail source(s) | "
                f"{task['main_jxl'].name} | their pixels are NOT in the TIFF "
                f"(--thumbnail-handling ignore); delete them yourself if you "
                f"do not want them")
            _note_kept_line(task["main_jxl"], f" KEPT {len(_orphan_thumbs)} ignored thumbnail source(s) | "
                f"{task['main_jxl'].name} | their pixels are NOT in the TIFF "
                f"(--thumbnail-handling ignore); delete them yourself if you "
                f"do not want them")
        _changed = [e[0] for e in task["entries"]
                    if _source_changed_since_read(e[0])]
        if _changed:
            _delete_stats["kept"] += (len(task["entries"])
                                      + len(task.get("ignored_thumbs", [])))
            logger.warning(
                f" KEPT {len(task['entries'])} source(s) | {task['main_jxl'].name} | "
                f"{', '.join(p.name for p in _changed)}: source changed since this run read it (re-exported or rewritten during the run?) — its current version was never archived")
            _note_kept_line(task["main_jxl"], f" KEPT {len(task['entries'])} source(s) | {task['main_jxl'].name} | "
                f"{', '.join(p.name for p in _changed)}: source changed since this run read it (re-exported or rewritten during the run?) — its current version was never archived")
            continue
        # A-015: the TIFF this run wrote must still be that file, right
        # before the delete (a crop saved over it, another run's output).
        _tiff_changed = None if was_skipped else _changed_since_written(final_tiff)
        if _tiff_changed:
            _delete_stats["kept"] += (len(task["entries"])
                                      + len(task.get("ignored_thumbs", [])))
            logger.warning(f" KEPT {len(task['entries'])} source(s) | "
                           f"{task['main_jxl'].name} | {_tiff_changed}, so it cannot "
                           f"prove the sources are archived")
            _note_kept_line(task["main_jxl"], f" KEPT {len(task['entries'])} source(s) | "
                           f"{task['main_jxl'].name} | {_tiff_changed}, so it cannot "
                           f"prove the sources are archived")
            continue
        _tag = " (already archived)" if was_skipped else ""
        if _interrupted():
            # Read again right before the delete (#702, review N1).
            _delete_stats["kept"] += (len(task["entries"])
                                      + len(task.get("ignored_thumbs", [])))
            logger.warning(f" KEEP (interrupted with Ctrl+C) | {task['main_jxl'].name}")
            _note_kept_line(task["main_jxl"], f" KEEP (interrupted with Ctrl+C) | {task['main_jxl'].name}")
            continue
        _done = []

        def _unlink_one(entry, _tag=_tag, was_skipped=was_skipped, _done=_done):
            jxl_path = entry[0]
            try:
                with _common._source_held(_G, jxl_path):
                    jxl_path.unlink()
                # Named apart from a fresh delete: this source was cleared
                # by a TIFF this run did not write.
                logger.info(f" DELETED source{_tag} | {jxl_path.name}")
                _done.append(was_skipped)
                _delete_stats["deleted"] += 1
                if was_skipped:
                    _delete_stats["deleted_archived"] += 1
            except Exception as e:
                _delete_stats["kept"] += 1
                logger.warning(f" KEEP (could not delete) | {jxl_path.name}: {e}")
                _note_kept_line(task["main_jxl"], f" KEEP (could not delete) | {jxl_path.name}: {e}")
        try:
            _unlink_group_whole(task["entries"], _unlink_one)
        finally:
            deleted += len(_done)
            deleted_skipped += sum(1 for w in _done if w)
    if deleted:
        _sk = f" ({deleted_skipped} already archived)" if deleted_skipped else ""
        logger.info(f" >Deleted {deleted} source JXL(s){_sk}")


# Matched case-insensitively: globbing "*.jxl"/"*.JXL" missed "Photo.Jxl" on
# case-sensitive filesystems (Linux/macOS) — skipped without a word.
JXL_EXTS = frozenset({".jxl"})


_path_excluded_below_root = _common._path_excluded_below_root


def _iter_jxls(*a, **k): return _common._iter_jxls(_G, *a, **k)


def find_jxls_flat(path):
    """Find JXL files in the top-level directory only (no subfolders) — modes 0 and 1."""
    return _iter_jxls(path.glob("*"), path)

def find_jxls_recursive(path):
    """Find all JXL files recursively"""
    return _iter_jxls(_common._walk_of(_G, path), path)

# X-B (2026-11-03 audit): below the export marker, modes 6/7 skip the JXL
# OUTPUT folders of the other tools — the recompressor's derivatives and the
# transcoder's JPEG archives sit next to the encoder's masters there, share
# their names, and resolve to the SAME 16B_TIFF output. (script, setting,
# shipped default); the shipped default is skipped too, like the encoder's
# _DECODER_DEFAULT_OUTPUT_FOLDERS.
# The recompressor's mode 1 and mode 3/5 folders by their SETTINGS too
# (A-082, 2.31.1-dev12): renamed, they were found as masters.
_OTHER_TOOL_FOLDER_SOURCES = (
    ("jxl_recompressor.py", "EXPORT_JXL_FOLDER", "16B_JXL_small"),
    ("jxl_recompressor.py", "CONVERTED_JXL_FOLDER", "recompressed_jxl"),
    ("jxl_recompressor.py", "JXL_FOLDER_NAME", "JXL_recompressed"),
    ("jxl_jpeg_transcoder.py", "EXPORT_JXL_FOLDER", "JXL_jpeg"),
    ("jxl_jpeg_transcoder.py", "JXL_SIBLING_FOLDER", "JXL_jpeg"),
    ("jxl_jpeg_transcoder.py", "CONVERTED_JXL_FOLDER", "converted_jxl"),
)
# The recompressor's fixed output names (its _RECOMPRESSOR_OUTPUT_FOLDERS —
# code, not a setting; tests/test_other_tool_folders.py pins the copy).
_OTHER_TOOL_FIXED_FOLDERS = frozenset(
    {"recompressed_jxl", "jxl_recompressed", "jxl_small", "16b_jxl_small"})
# Mode 4's fallback folder of the recompressor: <name>_JXL_small.
_OTHER_TOOL_SUFFIX_SOURCES = (("jxl_recompressor.py", "JXL_SUFFIX_REPLACE", "JXL_small"),)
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

def _is_thumbnail_jxl(jxl_path: Path) -> bool:
    """Return True if the JXL filename ends with the configured thumbnail suffix."""
    return bool(THUMBNAIL_SUFFIX) and jxl_path.stem.endswith(THUMBNAIL_SUFFIX)


def _has_internal_markers(info: dict) -> bool:
    """True when the marker map entry carries any jxlphoto-* marker."""
    return bool(info.get('group') or info.get('inherited') or info.get('subfiletype')
                or info.get('grayscale') or info.get('depth'))

def _parse_jxl_page_suffix(name: str):
    """Parse a JXL filename and return (stem, page_idx, is_thumbnail).

    Examples:
        "photo.jxl"              -> ("photo", 0, False)
        "photo_page2.jxl"        -> ("photo", 2, False)
        "photo_page1_thumbnail"  -> ("photo", 1, True)
    """
    stem = name
    is_thumbnail = False
    if THUMBNAIL_SUFFIX and stem.endswith(THUMBNAIL_SUFFIX):
        is_thumbnail = True
        stem = stem[:-len(THUMBNAIL_SUFFIX)]

    page_idx = 0
    m = re.search(r'_page(\d+)$', stem)
    if m:
        page_idx = int(m.group(1))
        stem = stem[:m.start()]

    return stem, page_idx, is_thumbnail

def _group_naming_path(main_jxl: Path, entries: list, was_marked_group: bool = None) -> Path:
    """Path whose NAME should name the reconstructed TIFF.

    The group's anchor is the lowest REAL page, so when page 0 of the original
    TIFF was a thumbnail the anchor is `scan_page1.jxl` and `scan.tif` came back
    as `scan_page1.tif`. Strip the page suffix to recover the original stem.

    Only for genuine multi-page groups: a STANDALONE third-party file named
    `photo_page2.jxl` is a whole image in its own right and must keep its name
    (renaming it to `photo.tif` could also collide with a real `photo.jxl`).

    was_marked_group: pass the PRE-filter group size when the caller dropped
    entries (e.g. --thumbnail-handling ignore) — a marked 2-page group that
    shrank to one real page must still shed its _page<N> suffix.
    """
    if was_marked_group is None:
        was_marked_group = len(entries) > 1
    if not was_marked_group:
        return main_jxl
    stem, _page, _thumb = _parse_jxl_page_suffix(main_jxl.stem)
    if stem and stem != main_jxl.stem:
        # Strip ONLY a suffix the encoder actually generated. It names page 0
        # with the plain stem and page N>0 with _pageN, so a numeric suffix is
        # generated only when it matches a real page > 0 — the anchor's
        # marker page index. A source TIFF named scan_page2.tif produces the
        # anchor scan_page2.jxl for page 0, whose `_page2` is part of the
        # ORIGINAL NAME; stripping it renamed the reconstruction to scan.tif
        # (and could collide with a real scan.tif). `_thumbnail` is only
        # generated for a page whose marker says it IS a thumbnail.
        _anchor = next((e for e in entries if e[0] == main_jxl), None)
        _anchor_page = _anchor[1] if _anchor else 0
        _anchor_thumb = bool(_anchor[2]) if _anchor else False
        if (_anchor_page > 0 and _page == _anchor_page) or (_thumb and _anchor_thumb):
            return main_jxl.with_name(stem + main_jxl.suffix)
    return main_jxl


def _read_multipage_markers_batch(jxls: list) -> dict:
    """Read the multi-page marker and related flags for many JXLs in as few
    exiftool calls as possible. Returns {jxl_path: {group_id, inherited,
    subfiletype, grayscale}}.

    Spawning one exiftool per file is far too slow for large libraries
    (~100ms/file -> tens of minutes for tens of thousands of files), so we pass
    files in large batches (_exiftool_batch: an argfile, so no Windows
    command-line limit and no [ ] wildcards) and parse exiftool's JSON, which
    is unambiguous.
    """
    markers: dict = {str(j): {'group': None, 'inherited': False, 'subfiletype': 0, 'grayscale': False, 'depth': None, 'page': None, 'pages': None, 'thumb': False, 'srcsum': None, 'extrasamples': None, 'tifftags': None, 'derived': False} for j in jxls}
    # normcase -> the exact key the caller will look up by.
    index = {os.path.normcase(str(j)): str(j) for j in jxls}
    answered = set()

    def on_no_output(chunk, r):
        # Fail closed for the delete gate: standalone defaults are the
        # safe fallback for DECODING, but a marked multi-page group
        # whose markers are unread splits into one-page groups whose
        # TIFFs pass every integrity check — so record the failure and
        # let the gate retain the sources of any affected group.
        logger.warning(f"Multipage marker read failed for a batch of {len(chunk)} "
                       f"file(s) (rc={r.returncode}); treating them as standalone — "
                       f"the delete gate will KEEP their sources this run")
        _mpg_marker_failures.update(os.path.normcase(str(j)) for j in chunk)

    def on_data(chunk, r, data):
        # exiftool exits non-zero when it fails on ANY file of the batch,
        # but still prints valid JSON for the rest. Discarding that JSON
        # would strip the markers from up to 399 healthy files because of
        # one unreadable one — multi-page groups would split into single
        # pages and grayscale/depth/subfiletype flags would be lost.
        # Parse what it did return; files absent from the JSON keep the
        # standalone defaults already seeded in `markers`.
        if r.returncode != 0:
            # exiftool exited non-zero: it failed on AT LEAST ONE file of
            # the batch, and a format-level failure may not even carry an
            # "Error" key in the JSON (the message goes to stderr with an
            # empty SourceFile-only entry). The healthy entries still
            # parse below — the markers they return keep the real groups
            # intact for DECODING — but no file of a partially-failed
            # batch can prove it is standalone rather than unread, so the
            # whole chunk is recorded and the delete gate retains its
            # sources this run (fail closed, like mpg_complete=False in
            # the recompressor).
            logger.warning(f"Marker read: exiftool rc={r.returncode} on a batch of {len(chunk)} file(s); "
                           f"using the {len(data)} entry/entries it returned, the rest are "
                           f"standalone — the delete gate will KEEP this batch's sources")
            _mpg_marker_failures.update(os.path.normcase(str(j)) for j in chunk)
        for entry in data:
            src = entry.get("SourceFile")
            # A-087: only a clean entry is an answer — an Error (an XMP
            # ExifTool could not parse too, R2) or no entry at all leaves the
            # file standalone for DECODING and in _mpg_marker_failures for the
            # delete gate (on_done), like a batch that failed.
            if src is None or entry.get("Error"):
                continue
            answered.add(os.path.normcase(str(Path(src))))
            # The page's own IFD tags (A-023), for every file answered —
            # whatever its Relation says (a JXL of another program has none).
            _page_ifd_tags[os.path.normcase(str(Path(src)))] = {
                t: entry[t] for t in _PAGE_IFD_TAGS if entry.get(t) not in (None, "")}
            rel = entry.get("Relation")
            # Round 115: the integrity record of every file answered ([] =
            # none), for _codesum_why.
            _codesum_tokens_by_jxl[os.path.normcase(str(Path(src)))] = [
                t for t in (str(v).strip() for v in
                            (rel if isinstance(rel, list) else ([] if rel is None else [rel])))
                if t.startswith(CODESUM_PREFIX)]
            # Round 123: the tag box mark of every file answered ([] = none),
            # for _tagbox_why.
            _tagbox_tokens_by_jxl[os.path.normcase(str(Path(src)))] = [
                t for t in (str(v).strip() for v in
                            (rel if isinstance(rel, list) else ([] if rel is None else [rel])))
                if t.startswith(TAGBOX_PREFIX)]
            if rel is None:
                continue
            # Relation may be a string or a list depending on cardinality.
            # A SCALAR is one value, not a comma-separated list: splitting it
            # would tear a legitimate user value ("Smith, John") into two —
            # and _read_source_markers_batch, which reads the same tag, has
            # always used the whole string. The two must agree.
            values = rel if isinstance(rel, list) else [str(rel)]
            info = {'group': None, 'inherited': False, 'subfiletype': 0, 'grayscale': False, 'depth': None, 'page': None, 'pages': None, 'thumb': False, 'srcsum': None, 'extrasamples': None, 'tifftags': None, 'derived': False}
            for token in values:
                token = str(token).strip()
                if token.startswith(DERIVED_XMP_PREFIX):
                    info['derived'] = True
                if token.startswith(TIFFTAG_PREFIX):
                    _tt = _parse_tifftag(token)
                    if _tt:
                        info['tifftags'] = (info['tifftags'] or []) + [_tt]
                elif token.startswith(DROPPEDPAGE_PREFIX):
                    # A-026: a thumbnail page the encoder left out, rebuilt
                    # from the main image (_rebuild_dropped_pages).
                    _dp = _parse_dropped_page(token)
                    if _dp:
                        _dropped_pages_by_jxl.setdefault(
                            os.path.normcase(str(Path(src))), []).append(_dp)
                elif token.startswith(EXTRASAMPLES_PREFIX):
                    try:
                        info['extrasamples'] = tuple(
                            int(v) for v in token[len(EXTRASAMPLES_PREFIX):].split(","))
                    except ValueError:
                        pass        # unreadable -> the old default
                elif token.startswith(SRCSUM_PREFIX):
                    # Which SOURCE BYTES made this output. Used only to tell
                    # the members of one split from leftovers of an earlier
                    # one — see _split_group_by_srcsum.
                    info['srcsum'] = token[len(SRCSUM_PREFIX):]
                elif token.startswith(MULTIPAGE_MARKER_PREFIX):
                    info['group'] = token[len(MULTIPAGE_MARKER_PREFIX):]
                elif token == ICC_INHERITED_FLAG:
                    info['inherited'] = True
                elif token.startswith(SUBFILETYPE_PREFIX):
                    try:
                        info['subfiletype'] = int(token[len(SUBFILETYPE_PREFIX):])
                    except ValueError:
                        pass
                elif token == GRAYSCALE_FLAG:
                    info['grayscale'] = True
                elif token.startswith(DEPTH_FLAG):
                    try:
                        info['depth'] = int(token[len(DEPTH_FLAG):])
                    except ValueError:
                        pass
                elif token.startswith(PAGES_PREFIX):
                    try:
                        info['pages'] = int(token[len(PAGES_PREFIX):])
                    except ValueError:
                        pass
                elif token.startswith(PAGE_PREFIX):
                    try:
                        info['page'] = int(token[len(PAGE_PREFIX):])
                    except ValueError:
                        pass
                elif token == THUMB_FLAG:
                    info['thumb'] = True
                elif token == _common.EXIF_INHERITED_FLAG:
                    # Round 119: the page's ExifIFD (or GPS IFD) is page 0's
                    # (round 118's D-6): never written on this page.
                    _exif_inherited_jxls.add(os.path.normcase(str(Path(src))))
            # normcase, like _read_source_markers_batch: exiftool can hand
            # back a differently-cased drive letter or flipped separators,
            # and an exact-case miss wrote the info under a key no caller
            # ever looks up — the file kept the standalone defaults, so a
            # marked multi-page group decoded as loose single pages (and
            # mode 8 deleted the sources page by page).
            key = os.path.normcase(str(Path(src)))
            if key in index:
                markers[index[key]] = info
            else:
                # A path this run did not ask about: there is no caller
                # key to file it under, so log it instead of stashing it
                # in the dict where it would be silently ignored.
                logger.warning(f"Marker read: path mismatch, treated as standalone | {src}")

    def on_error(chunk, e):
        # On any batch failure (a timeout raises TimeoutExpired into this
        # handler too), leave those files as standalone — the safe default
        # for DECODING. NOT for DELETING: the group markers are unread, so
        # no group containing these files can be proven complete and the
        # delete gate retains their sources this run (fail closed, like
        # the recompressor's mpg_complete=False from round 38).
        logger.warning(f"Multipage marker batch error ({e}); {len(chunk)} file(s) "
                       f"treated as standalone — the delete gate will KEEP their "
                       f"sources this run")
        _mpg_marker_failures.update(os.path.normcase(str(j)) for j in chunk)

    def on_done(chunk):
        # A-087: a file this chunk got no clean entry for (missing, an Error,
        # a path that came back as another one) is unread, never standalone.
        missing = [j for j in chunk if os.path.normcase(str(j)) not in answered
                   and os.path.normcase(str(j)) not in _mpg_marker_failures]
        if missing:
            logger.warning(f"Multipage markers of {len(missing)} file(s) could not be read; "
                           f"treated as standalone — the delete gate will KEEP their sources "
                           f"this run")
            _mpg_marker_failures.update(os.path.normcase(str(j)) for j in missing)
        answered.clear()

    _exiftool_batch(jxls, _PAGE_MARKER_BATCH_HEAD, "Multipage markers", on_data,
                    on_no_output=on_no_output, on_error=on_error, on_done=on_done)
    # A file asked about and given no clean answer: its page tags are unread
    # (A-023 d.) — never "it has none".
    _page_ifd_unread.update(k for k in index if k not in _page_ifd_tags)
    return markers



# Main JXLs whose marked multi-page group arrived with pages missing, keyed by
# os.path.normcase(str(main_jxl)). Mode 8 consults this before deleting: the
# one-page TIFF that was written is perfectly valid, so no integrity check
# downstream can tell that the other pages of the original only exist in the
# JXLs this run is about to remove. Same fail-closed rule as the encoder's
# _discarded_real_page_sources.
# {normcased main JXL: "truncated" | "inconsistent" | "extra"} — the KIND
# matters, because the advice differs: a truncated split has a page to go and
# find, disagreeing markers may have every page present and nothing to fetch,
# and an "extra" group holds files that do not belong to it at all.
_incomplete_groups = {}

# Files whose multipage-marker read FAILED this run (exiftool timeout, rc≠0,
# crash, empty output), keyed by os.path.normcase(str(path)). The standalone
# defaults the reader falls back to are the safe choice for DECODING a page,
# but they are also exactly what splits a marked multi-page group into
# one-page groups whose TIFFs are valid and deletable — so the delete gate
# refuses to delete any source of a group holding an unread file (fail
# closed, like _incomplete_groups; the same recipe as the recompressor's
# mpg_complete=False from round 38). Cleared by collect_multipage_groups on
# every run.
_mpg_marker_failures: set = set()
# Modes 6/7 without an explicit subfolder leave out the JXLs that carry a
# jxlphoto-derived marker (set by main() on every run, read by
# collect_multipage_groups): a derivative next to its master shares the
# master's name and lands on the same TIFF, whatever its folder is called.
_SKIP_DERIVED_INPUTS = False

# JXLs (normcased) whose decode this run had to CONVERT from linear sRGB into
# an A2B-only profile (a lossy ICC blob of a scanner profile): the TIFF is an
# approximation, so the delete gate keeps them. Cleared with the sets above.
_unfaithful_decodes: set = set()

# JXL (normcased) -> why its decode this run is a DEGRADED copy of the master
# (D2 of the 2026-10-08 audit): --depth 8 from a source deeper than 8 bits,
# or --basic replacing the profile recorded in XMP with djxl's. The TIFF is
# what the user asked for, but it is not the master any more, so the delete
# gate keeps the JXL (the toolkit's rule: a derivative never deletes).
_degraded_decodes: dict = {}

# JXL (normcased) -> the REDUCED_CODES its decode this run earned (A-003):
# written into the TIFF as jxlphoto-reduced tokens by copy_metadata, so a
# LATER run's --delete-skipped knows the TIFF is not a copy of the master.
# Cleared with the sets above.
_reduced_codes: dict = {}

# JXL (normcased) -> the ExtraSamples tuple its jxlphoto-extrasamples marker
# recorded (see EXTRASAMPLES_PREFIX). Kept beside the page entries, like
# srcsum_by_path, so the entry tuple does not widen at every unpack site.
# Cleared with the sets above.
_extrasamples_by_jxl: dict = {}

# JXL (normcased) -> [(code, type, bytes)] from its jxlphoto-tifftag markers
# (TIFFTAG_PREFIX). Same bookkeeping as _extrasamples_by_jxl.
_tifftags_by_jxl: dict = {}

# A-023/A-024 (the owner's decision #18): the IFD tags of a page that the
# decoder writes back into THAT page of the TIFF — a fixed list, never more.
# The encoder gives each page's JXL the page's own IFD in its EXIF (#696/#713);
# the rest of that EXIF (Make, Model, Software of page 0) is not the page's
# and is never copied to a page 1+. Read by value ('#') in the planning's
# batch read (_read_multipage_markers_batch), from the EXIF's IFD0.
_PAGE_IFD_TAGS = ("XResolution", "YResolution", "ResolutionUnit", "Orientation",
                  "PageNumber", "WhitePoint", "PrimaryChromaticities",
                  "XPosition", "YPosition")
_PAGE_MARKER_BATCH_HEAD = (_RELATION_BATCH_HEAD[:4]
                           + tuple(f"-IFD0:{t}#" for t in _PAGE_IFD_TAGS)
                           + _RELATION_BATCH_HEAD[4:])
# JXL (normcased) -> {tag name: value} of _PAGE_IFD_TAGS its EXIF holds (an
# empty dict: it holds none). Filled by the batch read for every file it
# ANSWERED; a file it was asked about and did not answer is in
# _page_ifd_unread — "cannot tell", and its group is an error (A-023 d.), never
# a TIFF without its page tags. Cleared with the sets above.
_page_ifd_tags: dict = {}
_page_ifd_unread: set = set()
# Round 115: JXL (normcased) -> its jxlphoto-codesum tokens ([] = none), for
# every file the batch read ANSWERED (a file it did not answer is read again
# by _codesum_why). Cleared with the sets above.
_codesum_tokens_by_jxl: dict = {}
# Round 123 (the checker's M-2): normcase(JXL) -> its jxlphoto-tagbox tokens
# as this run's marker batch read them, and -> the page of the TIFF this run
# wrote its pixels and its tag box's tags into (N-5). Run state.
_tagbox_tokens_by_jxl: dict = {}
_tagbox_file_page: dict = {}
# The JXLs this run checked that carry no integrity record (_codesum_problem
# "none"): said once at the end (_log_codesum_none). Cleared with the sets above.
_CODESUM_NONE: set = set()

# A-026: JXL (normcased) -> [(index, width, height, bits, samples,
# SubfileType)] from its DROPPEDPAGE_PREFIX tokens: the thumbnail pages the
# encoder left out of the TIFF it archived. Cleared with the sets above.
_dropped_pages_by_jxl: dict = {}
# Round 119: the JXLs (normcased) that carry jxlphoto-exif:inherited (a page
# after the first whose ExifIFD or GPS IFD the encoder took from page 0, D-6).
# Cleared with the sets above.
_exif_inherited_jxls: set = set()


def _parse_dropped_page(token: str):
    """(index, width, height, bits, samples, SubfileType) from one
    DROPPEDPAGE_PREFIX token, or None when it is malformed (skipped, like a
    malformed jxlphoto-tifftag token: never a failed decode)."""
    try:
        idx, size, bits, spp, sft = token[len(DROPPEDPAGE_PREFIX):].split(":")
        w, h = (int(v) for v in size.split("x"))
        rec = (int(idx), w, h, int(bits), int(spp), int(sft))
    except ValueError:
        return None
    if rec[0] < 0 or w <= 0 or h <= 0 or rec[3] not in (8, 16) or rec[4] not in (1, 2, 3, 4):
        return None
    return rec


_magick_out_path = _common._magick_out_path


# Decision #22 (2.31.1-dev9): the numeric types a jxlphoto-tifftag token may
# carry, with the struct code of one value (a RATIONAL is two LONGs).
_TIFFTAG_NUMERIC = {3: "H", 4: "I", 5: "I", 8: "h", 9: "i", 10: "i", 11: "f", 12: "d",
                    16: "Q", 17: "q"}


def _parse_tifftag(token: str):
    """(code, type, payload) from one TIFFTAG_PREFIX token, or None when it is
    malformed (skipped: a bad marker must not fail the decode).

    A byte type (1/2/6/7: "<code>:<type>:<hex>") gives its bytes. A numeric
    type ("<code>:<type>:<hex>:<II|MM>", decision #22) gives its VALUES, read
    in the byte order the token names, as a tuple (a RATIONAL's numerators and
    denominators in turn): tifffile writes them in the order of the TIFF it
    writes. A wrong length, an unknown order or a pointer type is malformed."""
    try:
        parts = token[len(TIFFTAG_PREFIX):].split(":")
        code, dtype = int(parts[0]), int(parts[1])
        if code < 32768:
            return None
        if dtype in (1, 2, 6, 7) and len(parts) == 3:
            return code, dtype, bytes.fromhex(parts[2])
        if dtype in _TIFFTAG_NUMERIC and len(parts) == 4 and parts[3] in ("II", "MM"):
            raw = bytes.fromhex(parts[2])
            ch = _TIFFTAG_NUMERIC[dtype]
            size = struct.calcsize(ch) * (2 if dtype in (5, 10) else 1)
            if not raw or len(raw) % size:
                return None
            n = len(raw) // struct.calcsize(ch)
            return code, dtype, struct.unpack(("<" if parts[3] == "II" else ">")
                                              + f"{n}{ch}", raw)
        return None
    except (ValueError, IndexError, struct.error):
        return None


def _tagbox_tifftags(jxl_path) -> list:
    """The tags of the JXL's tag box (round 123, U-17) as _parse_tifftag
    gives a token's: (code, type, bytes) for a byte type, (code, type, values)
    for a numeric one -- [] when the file has none. A box that cannot be read
    gives one entry (None, None, why): _tifftag_extratags raises it."""
    try:
        recs = _common._tagbox_records(jxl_path)
    except _common._TagBoxError as e:
        return [(None, None, f"its tag box cannot be read ({e})")]
    out = []
    for code, dtype, raw, order in recs or ():
        if dtype in (1, 2, 6, 7):
            out.append((code, dtype, raw))
            continue
        token = f"{TIFFTAG_PREFIX}{code}:{dtype}:{raw.hex()}:{order}"
        parsed = _parse_tifftag(token)
        if parsed is None:
            return [(None, None, f"tag {code} of its tag box is of type {dtype}, which "
                                 f"this version does not write back")]
        out.append(parsed)
    return out


def _tifftag_extratags(jxl_path) -> list:
    """tifffile `extratags` restoring the page's private tags: bytes as they
    were, numeric values with their type and count (a RATIONAL counts its
    pairs). RuntimeError when the page's tag box could not be read (round
    123): the group's error, the JXL kept."""
    out = []
    for code, dtype, payload in _tifftags_by_jxl.get(os.path.normcase(str(jxl_path)), ()):
        if code is None:
            raise RuntimeError(f"{payload} | {Path(jxl_path).name}")
        if dtype in (16, 17):
            # LONG8/SLONG8 exist in a BigTIFF only; the decoder writes a
            # classic TIFF, which ExifTool then refuses to touch ("Bad
            # format (16)"): the tag is left out, said, never a failed decode.
            logger.warning(f"  >private tag {code} (type {dtype}, a BigTIFF type) is not "
                           f"written back into a classic TIFF | {Path(jxl_path).name}")
            continue
        if isinstance(payload, (bytes, bytearray)):
            out.append((code, dtype, len(payload), payload, True))
        else:
            count = len(payload) // 2 if dtype in (5, 10) else len(payload)
            out.append((code, dtype, count, tuple(payload), True))
    return out


def _page_rational(value):
    """(numerator, denominator) of a RATIONAL that ExifTool printed by number
    ('#'), or None when it is not one (a value that does not parse leaves the
    tag out, as before A-023)."""
    from fractions import Fraction
    try:
        f = Fraction(str(value).strip())
    except (ValueError, ZeroDivisionError):
        return None
    if f < 0:
        return None
    # The printed decimal itself when it fits two LONGs (38.02513505 stays
    # 38.02513505), else the closest fraction that does.
    for limit in (None, 10 ** 9, 10 ** 6, 10 ** 3):
        g = f if limit is None else f.limit_denominator(limit)
        if g.numerator <= 0xFFFFFFFF and g.denominator <= 0xFFFFFFFF:
            return int(g.numerator), int(g.denominator)
    return None


def _page_resolution_kwargs(jxl_path) -> dict:
    """tifffile's `resolution` / `resolutionunit` for the page this JXL holds
    (A-023, A-024): its EXIF's own values. A resolution without a unit is
    INCH — TIFF 6.0's default, which tifffile does not apply (it wrote NONE and
    2400 dpi became 2400 "per nothing"). No resolution in the JXL: nothing
    (tifffile's own, as before)."""
    tags = _page_ifd_tags.get(os.path.normcase(str(jxl_path))) or {}
    x = _page_rational(tags.get("XResolution")) if "XResolution" in tags else None
    y = _page_rational(tags.get("YResolution")) if "YResolution" in tags else None
    if x is None or y is None:
        return {}
    try:
        unit = int(tags.get("ResolutionUnit"))
    except (TypeError, ValueError):
        unit = None
    if unit not in (1, 2, 3):
        unit = 2
    return {"resolution": (x, y), "resolutionunit": unit}


def _page_ifd_extratags(jxl_path) -> list:
    """tifffile `extratags` with the other tags of _PAGE_IFD_TAGS for a page
    after the first (A-023): the first page gets them from copy_metadata's
    EXIF copy. Each with its TIFF type: Orientation SHORT, PageNumber SHORT×2,
    WhitePoint RATIONAL×2, PrimaryChromaticities RATIONAL×6, X/YPosition
    RATIONAL. A value that does not parse is left out."""
    tags = _page_ifd_tags.get(os.path.normcase(str(jxl_path))) or {}
    out = []
    try:
        o = int(tags["Orientation"])
        if 1 <= o <= 8:
            out.append((274, 3, 1, o, True))
    except (KeyError, TypeError, ValueError):
        pass
    try:
        pn = tuple(int(v) for v in str(tags["PageNumber"]).split())
        if len(pn) == 2 and all(0 <= v <= 0xFFFF for v in pn):
            out.append((297, 3, 2, pn, True))
    except (KeyError, TypeError, ValueError):
        pass
    for name, code, count in (("WhitePoint", 318, 2), ("PrimaryChromaticities", 319, 6),
                              ("XPosition", 286, 1), ("YPosition", 287, 1)):
        if name not in tags:
            continue
        vals = [_page_rational(v) for v in str(tags[name]).split()]
        if len(vals) != count or any(v is None for v in vals):
            continue
        out.append((code, 5, count, tuple(n for pair in vals for n in pair), True))
    return out


# === Round 119 (U-14, U-21, U-23, U-24; revokes the owner's decision #18) ===
# Each page of the TIFF gets exactly the tags its JXL's EXIF block holds, AS
# STORED (the master's block is the TIFF page's own since round 118): its
# IFD0 tags, its ExifIFD, GPS and Interop IFDs, written into the page by
# _common._tiff_patch_page right after tifffile wrote the pixels and before
# ExifTool writes the XMP. tifffile's own resolution (1/1, no unit: U-23) goes
# when the block has none; nothing else of the decoder's is added (no
# Software/ImageDescription clean-up: U-21). The layout tags stay tifffile's
# (a SampleFormat of 4 comes back: U-24), the private tags come from their
# jxlphoto-tifftag tokens (a token wins over the same code in the block), the
# XMP, ICC, IPTC and Photoshop blocks from where they always came. Page 0's
# maker note is copied by ExifTool (`-MakerNotes`, which moves it with its
# offsets); a later page's goes in raw, moved with its offsets
# (_maker_note_moved), or is LEFT OUT -- never with offsets that point
# outside it -- and the TIFF is then a reduced decode ("exif"). A note that is
# plain bytes (round 129, #1119: SilverFast's, a text one) goes into its page,
# whichever it is, after ExifTool's last write (_patch_plain_notes): with it in
# the TIFF, ExifTool refuses to write the file under many a Make. A page that
# inherited page 0's ExifIFD or GPS IFD (jxlphoto-exif:inherited) gets none.
# A block that cannot be read raw: that page's EXIF is copied tag by tag, as
# before (a WARNING); a patch that fails is a failed metadata copy.
_PATCH_RESOLUTION_TAGS = (282, 283, 296)
_PATCH_FOREIGN_LAYOUT_TAGS = _common._PATCH_FOREIGN_LAYOUT_TAGS


def _page_exif_block(jxl_path):
    """(byte order, dirs) of the JXL's EXIF block read raw (byte order None
    and empty directories when it holds none), or None when it cannot be
    read: that page's EXIF is then copied tag by tag (a WARNING)."""
    try:
        return _common._exif_dirs(jxl_path, 0, _G)
    except _common._RawTiffError as e:
        logger.warning(f"  >EXIF copied tag by tag: the EXIF block of "
                       f"{Path(jxl_path).name} cannot be read raw ({e})")
        return None


def _page_patch_plan(jxl_path, block, page_no, samples, first_block):
    """What _tiff_patch_page writes into the TIFF page made from `jxl_path`:
    a dict with set_tags, remove, subdirs, maker_note, src_bo, 'mn0' (page
    0's maker note, copied by ExifTool after the patch: its _RawTag or None),
    'mn' (the raw maker note written on a later page, or a plain one: its
    _RawTag or None), 'plain' (a maker note that is plain bytes, any page:
    _patch_plain_notes writes it after ExifTool; its _RawTag or None)
    and left_out [(directory, code, why)]. `block` is _page_exif_block's,
    `samples` the page's samples per pixel, `first_block` page 0's block
    (None when the group has no readable page 0)."""
    bo, dirs = block
    tt_codes = {c for c, _t, _r in _tifftags_by_jxl.get(os.path.normcase(str(jxl_path)), ())}
    skip0 = (set(_common._TIFF_STRUCTURAL_TAGS) | set(_common._VERIFY_EXIF_POINTERS)
             | set(_common._VERIFY_OTHER_POINTERS) | set(_common._VERIFY_TIFF_ELSEWHERE)
             | _PATCH_FOREIGN_LAYOUT_TAGS | tt_codes)
    left = []

    def usable(name, code, t):
        if t.type in _common._PATCH_REFUSED_TYPES:
            left.append((name, code, f"type {t.type}, which a classic TIFF does not hold"))
            return False
        if t.value is None:
            left.append((name, code, f"{t.size:,} bytes, not loaded"))
            return False
        return True

    set_tags = {}
    for code, t in dirs["IFD0"].items():
        if code == 339 and _common._sample_format_kept(t, bo):
            if t.count != samples:
                left.append(("IFD0", code, f"SampleFormat for {t.count} samples on a page "
                                           f"of {samples}"))
                continue
        elif code in skip0:
            continue
        if usable("IFD0", code, t):
            set_tags[code] = (t.type, t.count, bytes(t.value))
    subdirs = {n: {} for n in ("ExifIFD", "GPS", "Interop")}
    for name in subdirs:
        for code, t in dirs[name].items():
            if name == "ExifIFD" and code in (40965, _common._VERIFY_MAKER_NOTE):
                continue
            if code in _common._PATCH_REFUSED_CODES:
                # A pointer's code inside an EXIF directory (a phone's 514
                # in its ExifIFD): it points into the old file, never
                # carried (round 119's check, N-9: it failed the page).
                left.append((name, code, "a pointer's tag code inside this directory"))
                continue
            if usable(name, code, t):
                subdirs[name][code] = (t.type, t.count, bytes(t.value))
    mn = dirs["ExifIFD"].get(_common._VERIFY_MAKER_NOTE)
    if page_no and os.path.normcase(str(jxl_path)) in _exif_inherited_jxls:
        names = _common._exif_dirs_inherited(
            dirs, bo, None if first_block is None else first_block[1],
            None if first_block is None else first_block[0])
        for n in names:
            subdirs[n] = {}
        if "ExifIFD" in names:
            mn = None
    plan = {"set_tags": set_tags,
            "remove": {c for c in _PATCH_RESOLUTION_TAGS if c not in set_tags},
            "subdirs": subdirs, "maker_note": None, "src_bo": bo,
            "mn0": None, "mn": None, "plain": None, "left_out": left}
    if _common._maker_note_plain(mn):
        plan["plain"] = plan["mn"] = mn
    elif mn is not None and not page_no:
        plan["mn0"] = mn
    elif mn is not None:
        if not usable("ExifIFD", _common._VERIFY_MAKER_NOTE, mn):
            pass
        elif _common._maker_note_moved(mn.value, bo, mn.offset, mn.offset) is None:
            left.append(("ExifIFD", 37500, "the camera's maker note: its inner offsets "
                                           "cannot be proven to follow it"))
        else:
            plan["maker_note"] = (mn.type, mn.count, bytes(mn.value), mn.offset)
            plan["mn"] = mn
    return plan


# Round 130 (#1126): how long, in seconds, the decoder waits for its own new
# TIFF while another program (a virus scanner, an indexer, a viewer) holds it.
_HELD_WAIT = 2.0


def _wait_while_held(path) -> str:
    """None as soon as the new TIFF can be opened for writing, else why it
    cannot: another program still holds it after _HELD_WAIT seconds (a try
    every 0.1 s), or it is gone (never waited for). Nothing is written here:
    the caller writes once, after it, and a write that fails half-way is
    never tried again."""
    end = time.monotonic() + _HELD_WAIT
    while True:
        try:
            with open(path, "r+b"):
                return None
        except (FileNotFoundError, NotADirectoryError):
            return "the new TIFF is gone: another program moved or deleted it"
        except OSError as e:
            if time.monotonic() >= end:
                return (f"another program holds the new TIFF ({e.strerror or e}); nothing "
                        f"was lost, run again")
        time.sleep(0.1)


def _patch_tiff_pages(tiff_path, plans) -> str:
    """Apply each page's _page_patch_plan to the TIFF ({file page: plan}),
    page by page. A maker note in another byte order than the TIFF's is left
    out like one that cannot move. Returns None, or what failed (the TIFF is
    then as the failing patch found it: each patch undoes itself)."""
    for page, plan in sorted(plans.items()):
        try:
            if plan["maker_note"] is not None:
                file_bo = _common._raw_tiff(tiff_path).byteorder
                if plan["src_bo"] != file_bo:
                    plan["maker_note"] = plan["mn"] = None
                    plan["left_out"].append(("ExifIFD", 37500, "the camera's maker note: "
                                             "its byte order is not the TIFF's"))
            _common._tiff_patch_page(tiff_path, page, plan["set_tags"], plan["remove"],
                                     plan["subdirs"], plan["maker_note"], plan["src_bo"])
        except _common._RawTiffError as e:
            return f"page {page}: {e}"
        except OSError as e:
            return f"page {page}: {e}"
    return None


def _patch_plain_notes(tiff_path, plans) -> str:
    """Round 129 (#1119): put the maker notes that are plain bytes
    (SilverFast's LSI1, a text one: _common._maker_note_plain) into their
    pages, AFTER ExifTool's last write of the TIFF: with one inside, under a
    Make whose notes are a directory (Canon, Nikon, Minolta, Sony...),
    ExifTool refuses every write of the file. The page's EXIF directories are
    written again with the note (_tiff_patch_page: appended, one pointer
    changed, read back, undone on any failure), their tags read from the TIFF
    at this moment, never taken from the plan: ExifTool's write may have
    changed them (an orientation reset). The pointers are left out:
    _tiff_patch_page makes them.
    Round 130 (#1133): and set right what ExifTool's copy of page 0's camera
    note does to the later pages: it lands in the EXIF of every one of them. A
    page without a note loses it again, one with a note of its own gets that
    one back, moved with its offsets (plan["maker_note"]).
    The TIFF was closed after ExifTool's write, and another program may hold
    it by now: waited for (_wait_while_held), before the first read. None, or
    what failed (the TIFF then has the pages before it patched and is thrown
    away)."""
    copied = (plans.get(0) or {}).get("mn0") is not None
    if any(pl.get("plain") is not None or (copied and p) for p, pl in plans.items()):
        held = _wait_while_held(tiff_path)
        if held:
            return held
    for page, plan in sorted(plans.items()):
        t = plan.get("plain")
        if t is None and not (copied and page):
            continue
        try:
            bo, dirs = _common._exif_dirs(tiff_path, page)
            if t is not None:
                note, note_bo = (t.type, t.count, bytes(t.value), t.offset), bo
            else:
                there = dirs["ExifIFD"].get(_common._VERIFY_MAKER_NOTE)
                note, note_bo = plan["maker_note"], plan["src_bo"]
                if there is None or (note is not None and _common._maker_note_relocated(
                        plan["mn"], there)):
                    continue
            subdirs = {n: {c: (x.type, x.count, x.value) for c, x in dirs[n].items()
                           if c not in _common._VERIFY_EXIF_POINTERS
                           and c != _common._VERIFY_MAKER_NOTE}
                       for n in ("ExifIFD", "GPS", "Interop")}
            if any(v[2] is None for d in subdirs.values() for v in d.values()):
                return f"page {page}: an EXIF tag is too large to be written again"
            _common._tiff_patch_page(tiff_path, page, subdirs=subdirs, maker_note=note,
                                     src_bo=note_bo)
        except (_common._RawTiffError, OSError) as e:
            return f"page {page}: {e}"
    return None


def _maker_notes_landed(tiff_path, plans) -> str:
    """After ExifTool's write: every maker note the pages should hold is in
    the TIFF and none points outside itself (round 118's B-1). None, or what
    is wrong. A note passes when:
    - it is plain bytes (_common._maker_note_plain) and exactly the JXL's:
      nothing below excuses another byte in it (round 129);
    - it moved with its offsets (_maker_note_relocated), or
    - it has the JXL's bytes and none of its inner offsets that pointed
      inside it now points outside it (0 from _maker_note_pointers_outside);
    - on page 0 only, when ExifTool REBUILT it (other bytes or size: it
      re-lays out a camera's note when it copies it -- values reordered,
      padding and a preview kept outside the note dropped; check B-1 of
      round 119) or its offsets cannot be found (None: no IFD at the usual
      places), when ExifTool's own reading of the maker note says the same
      in the TIFF as in the JXL
      (_maker_note_readings_problem). ExifTool reads no maker note of a page
      >= 1, so there the two strict rules above are the only ones."""
    want = {p: (pl["mn0"] or pl["mn"], pl["src_bo"], pl.get("jxl"))
            for p, pl in plans.items() if pl["mn0"] is not None or pl["mn"] is not None}
    if not want:
        return None
    try:
        for page, (a, abo, jxl) in sorted(want.items()):
            bo, dirs = _common._exif_dirs(tiff_path, page)
            b = dirs["ExifIFD"].get(_common._VERIFY_MAKER_NOTE)
            if b is None or b.value is None:
                return f"page {page}: the maker note is not in the TIFF"
            same = bytes(a.value) == bytes(b.value)
            if _common._maker_note_plain(a):
                if same:
                    continue
                return f"page {page}: the maker note is not the JXL's (other bytes)"
            if _common._maker_note_relocated(a, b):
                continue
            outside = _common._maker_note_pointers_outside(a, abo, b) if same else None
            if same and outside == 0:
                continue
            if same and outside:
                return (f"page {page}: the maker note has the JXL's bytes at another "
                        f"place, {outside} offset(s) inside it now pointing outside it")
            # Rebuilt by ExifTool, or offsets that cannot be found ("cannot
            # tell" is never "fine" on its own: N-3 of round 119's check).
            if page != 0 or jxl is None:
                return (f"page {page}: the maker note is not the JXL's (other bytes, or "
                        f"offsets inside it that cannot be found)")
            why = _maker_note_readings_problem(jxl, tiff_path, same_bytes=same)
            if why and why.startswith(_common._MN_NOTHING_READ):
                # Round 124: a note ExifTool reads nothing of (a malformed
                # Sony note whose PrintIM it drops) cannot be proven either
                # way: the metadata check reports it (WARNING, the JXL kept,
                # _REPORTED's "if_note_unparsed"), never the file's error.
                continue
            if (not same and a.size == b.size
                    and not _common._maker_note_exiftool_copy(_G, jxl, a, b)):
                # M-1 of round 124's check: a note of the JXL's size was not
                # rebuilt; it differs only in the offsets ExifTool moved
                # (_maker_note_relocated, which failed above) or is
                # ExifTool's own copy of the JXL's note (it repairs a
                # malformed one at the same size) -- anything else is
                # damage, whatever ExifTool reads of it. A rebuilt note
                # (another size) is judged by the reading alone.
                return (f"page {page}: the maker note has the JXL's size but bytes other "
                        f"than its moved offsets differ")
            if why:
                return f"page {page}: {why}"
    except _common._RawTiffError as e:
        return f"the TIFF cannot be read back ({e})"
    return None


# Maker note values ExifTool changes on purpose when it copies a note
# (common, round 124: the decoder's rule and the verifier share them).
_MAKER_NOTE_PREVIEW_SIZES = _common._MAKER_NOTE_PREVIEW_SIZES


def _maker_note_readings_problem(jxl_path, tiff_path, same_bytes=False):
    """None when ExifTool reads the TIFF's maker note (page 0) as it reads
    the JXL's (_common._maker_note_reading_problem: no value lost but what a
    rebuild drops, none changed but an offset or a preview's size); or what
    is wrong. A reading that fails is a problem (fail closed)."""
    try:
        sread, dread = (list(side.values())[0] for side in _common._exiftool_readings(
            _G, [[str(jxl_path)], [str(tiff_path)]]))
    except (RuntimeError, OSError, subprocess.SubprocessError, IndexError) as e:
        return f"ExifTool's reading of the maker note could not be compared ({e})"
    return _common._maker_note_reading_problem(sread, dread, "the JXL's", "the TIFF's",
                                               same_bytes=same_bytes)


def _note_exif_left_out(jxl_path, plan, main_jxl=None, page=0) -> None:
    """One WARNING per page for the EXIF tags its TIFF page could not take;
    the decode is then not a full copy ("exif": --delete-skipped keeps the
    JXL). What it names is recorded for the metadata check of the group
    (`main_jxl`'s) under the TIFF's `page` (_unarchived_content_keys, #1120):
    a loss said here is reported, never the group's error."""
    if not plan["left_out"]:
        return
    _unarchived_content_keys.setdefault(
        os.path.normcase(str(main_jxl or jxl_path)), set()).update(
            {(page, "MakerNotes" if c == 37500 else d, str(c))
             for d, c, _w in plan["left_out"]})
    what = ", ".join(f"{d} {c} ({why})" for d, c, why in plan["left_out"][:4])
    more = len(plan["left_out"]) - 4
    _mark_degraded(jxl_path, f"EXIF tags not carried: {what}", "exif")
    logger.warning(f"  >Not carried into the TIFF: {what}"
                   + (f" and {more} more" if more > 0 else "")
                   + f" | {Path(jxl_path).name}")
    _note_not_perfect(jxl_path, NP_METADATA, f"EXIF tags not carried into the TIFF: {what}"
                      + (f" and {more} more" if more > 0 else ""), action="JXL kept")


def _restored_tag_names(jxl_path, tiff_path) -> list:
    """ExifTool's names of the private tags this page restored raw (its
    jxlphoto-tifftag markers, written by tifffile) that it knows by a name
    (#698): Adobe Camera Raw's 65000+ tags (65000 OwnerName, 65102
    WhiteBalance...). One read of the TIFF's IFD0, only for a page that has
    such markers; a failed read names nothing (as before)."""
    codes = {code for code, _t, _r in
             _tifftags_by_jxl.get(os.path.normcase(str(jxl_path)), ())}
    if not codes:
        return []
    try:
        r = _run_exiftool_argfile(["-s", "-D", "-IFD0:all", str(tiff_path)],
                                  timeout=EXIFTOOL_TIMEOUT)
    except Exception:
        return []
    names = []
    for line in (r.stdout or "").splitlines():
        parts = line.split(None, 2)          # "65000 OwnerName : abc"
        if (len(parts) >= 2 and parts[0].isdigit() and int(parts[0]) in codes
                and parts[1] != ":"):
            names.append(parts[1])
    return names


def _restored_tag_exclusions(names) -> list:
    """`--<name>` for the EXIF copy (#698): writing a tag of that name moved
    or deleted the raw one tifffile had put back in IFD0. It leaves out the
    camera's ExifIFD tag of the same name too (review S4: WhiteBalance,
    Contrast, OwnerName, SerialNumber...) — _restored_tag_exif_copy puts
    those back."""
    return ["--" + n for n in names]


def _restored_tag_exif_copy(names, source, tiff_path):
    """The command that copies the ExifIFD tags _restored_tag_exclusions left
    out, or None: `-wm cg` creates them and touches no existing tag, so the
    raw IFD0 ones stay (a group-qualified exclusion kept the ExifIFD tags but
    deleted the raw ones: ExifTool writes a name in one IFD by removing it
    from the others). Its own command: -wm is global to a command."""
    if not names:
        return None
    return (["-overwrite_original", "-wm", "cg", "-tagsfromfile", source]
            + [f"-ExifIFD:{n}#" for n in names] + [str(tiff_path)])


def _extrasamples_kwarg(jxl_path):
    """tifffile's `extrasamples` for a page with a 2nd/4th channel: the value
    the encoder recorded, or unassociated alpha (the old, only, behaviour) for
    a JXL without the marker."""
    return _extrasamples_by_jxl.get(os.path.normcase(str(jxl_path))) or 'UNASSALPHA'


def _mark_degraded(jxl_path, why: str, code: str = None) -> None:
    _degraded_decodes.setdefault(os.path.normcase(str(jxl_path)), why)
    if code:
        _mark_reduced(jxl_path, code)


def _mark_reduced(jxl_path, code: str) -> None:
    """Record why this run's decode of `jxl_path` is not a full copy (one of
    REDUCED_CODES), for the jxlphoto-reduced tokens of its TIFF (A-003)."""
    _reduced_codes.setdefault(os.path.normcase(str(jxl_path)), set()).add(code)


def _none_mark_packet(sources) -> bytes:
    """The XMP packet of a --none TIFF (#1112): one dc:Relation item and
    nothing else, "jxlphoto-reduced:none:<path id>:<content id>" -- the ids
    jxlphoto-src and jxlphoto-srcsum carry elsewhere (_provenance_marker_args).
    Never as jxlphoto-src: the TIFF would then be taken for this decoder's own
    output, and it has no pixel record to see an edit by."""
    token = f"{REDUCED_PREFIX}none:{_source_path_id(sources[0])}"
    try:
        token += ":" + _file_content_id(sources)
    except OSError:
        pass                    # never fail a conversion over a mark
    return ("<?xpacket begin='\ufeff' id='W5M0MpCehiHzreSzNTczkc9d'?>\n"
            "<x:xmpmeta xmlns:x='adobe:ns:meta/'>"
            "<rdf:RDF xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'>"
            "<rdf:Description rdf:about='' xmlns:dc='http://purl.org/dc/elements/1.1/'>"
            f"<dc:relation><rdf:Bag><rdf:li>{token}</rdf:li></rdf:Bag></dc:relation>"
            "</rdf:Description></rdf:RDF></x:xmpmeta>\n<?xpacket end='w'?>").encode("utf-8")


def _none_mark_there(tiff_path) -> bool:
    """Does the TIFF carry the mark of _none_mark_packet? False when it cannot
    be read."""
    try:
        with tifffile.TiffFile(str(tiff_path)) as tif:
            tag = tif.pages[0].tags.get(700)
            return tag is not None and (REDUCED_PREFIX + "none:").encode() in bytes(tag.value)
    except Exception:
        return False


def _group_reduced_codes(page_entries, strategy, target_icc_path) -> list:
    """The jxlphoto-reduced codes of the TIFF of this group, sorted: those
    this run recorded for its JXLs (_mark_reduced), plus matrix / target-icc
    for a --matrix decode (A-003)."""
    codes = set()
    for e in page_entries:
        codes |= _reduced_codes.get(os.path.normcase(str(e[0])), set())
    if strategy == "matrix":
        codes.add("matrix")
        if target_icc_path:
            codes.add("target-icc")
    return sorted(codes)

# Groups this run REFUSED to merge: they carry MORE members than the split
# recorded and nothing could tell which ones belong (see _split_group_by_srcsum).
# Every member is decoded standalone instead, and main() counts these as errors —
# writing a TIFF that silently contains a page from a different encode is worse
# than failing. [(main_jxl_path_str, reason)]
_group_conflicts = []


def _split_group_by_srcsum(entries: list, declared: int, srcsum_by_path: dict):
    """Tell one split's members from leftovers of an EARLIER split.

    The group id is derived from the SOURCE, so before v2.0.2 it survived a
    re-encode: encode a 3-page scan (real, thumbnail, IR) with
    --thumbnail-mode exclude and you get pages {0, 2}; decode that, re-encode
    the 2-page result in the same folder and you get pages {0, 1} — while
    `_page2.jxl` from the first round stays on disk carrying the same group id.
    Merging all three writes a TIFF with a duplicated page and reports no error.

    Every output also records jxlphoto-srcsum, the id of the source BYTES, so
    the members of ONE encode share a srcsum and leftovers of another do not.
    When exactly one srcsum bucket holds `declared` members, that bucket is the
    split and the rest are orphans.

    Returns (kept, orphans), or (None, None) when the evidence does not single
    out one bucket — "cannot tell" must never guess.
    """
    if declared <= 0:
        return None, None
    buckets: dict = {}
    for e in entries:
        s = srcsum_by_path.get(str(e[0]))
        if not s:
            return None, None       # a member with no srcsum: no evidence at all
        buckets.setdefault(s, []).append(e)
    complete = [b for b in buckets.values() if len(b) == declared]
    if len(complete) != 1:
        return None, None
    kept = complete[0]
    # A bucket that is "complete" only because a page index repeats is not a
    # split. Duplicate (page, thumb) keys are demoted before this runs, so this
    # is belt-and-braces rather than a live case.
    if len({(e[1], e[2]) for e in kept}) != len(kept):
        return None, None
    kept_paths = {str(e[0]) for e in kept}
    orphans = [e for e in entries if str(e[0]) not in kept_paths]
    return kept, orphans


def _emit_incomplete_warnings(pending: list, srcsum_by_path: dict):
    """Log the incomplete-group warnings deferred from collect_multipage_groups.

    Deferred because the right advice for a TRUNCATED group depends on the other
    groups in the same folder. An archive split by v2.0.0/v2.0.1 carries the
    legacy group id (a hash of the source path alone); a page re-encoded by
    v2.0.2+ carries the new id (path + page set). One split then lands in TWO
    groups, both looking truncated, while every page is in fact present — and
    "point the run at the folder holding every page" sends the user hunting for
    a page that isn't missing.

    The decoder cannot recompute either hash (the source path is not in the
    markers), so the mixture is detected structurally: several truncated groups
    in one folder, one source stem, one source checksum throughout, disjoint
    pages, and together exactly the split size every group recorded. Nothing
    short of that is called mixed-version — a genuinely missing page keeps the
    old advice.
    """
    mixed: set = set()      # indices into pending that form such a fragment
    clusters: dict = {}
    for i, rec in enumerate(pending):
        # Only count-truncated groups with a recorded split size can be checked
        # this way; disagreeing markers and count-less legacy archives keep
        # their own advice.
        if rec['disagree'] or rec['declared'] is None:
            continue
        stems = {_parse_jxl_page_suffix(e[0].stem)[0] for e in rec['entries']}
        if len(stems) != 1:
            continue
        clusters.setdefault((str(rec['main'].parent), stems.pop()), []).append(i)
    for (_folder, _stem), idxs in clusters.items():
        if len(idxs) < 2:
            continue
        entries = [e for i in idxs for e in pending[i]['entries']]
        srcsums = {srcsum_by_path.get(str(e[0])) for e in entries}
        declared = {pending[i]['declared'] for i in idxs}
        page_keys = [(e[1], e[2]) for e in entries]
        if (len(declared) != 1 or len(srcsums) != 1 or None in srcsums
                or len(set(page_keys)) != len(page_keys)
                or len(page_keys) != next(iter(declared))):
            continue
        mixed.update(idxs)

    for i, rec in enumerate(pending):
        # The tail depends on WHY. A truncated split has a missing page to go
        # and find; disagreeing markers — and mixed-version fragments — may
        # have every page present and nothing to fetch.
        if rec['disagree']:
            _advice = ("the markers are inconsistent, so this run cannot tell what "
                       "the split should contain")
            _kept = (". The sources will be KEPT — nothing here proves the TIFF is "
                     "complete (--allow-incomplete-groups overrides that)")
        elif i in mixed:
            _advice = ("every page appears to be here — the pages carry one source "
                       "checksum but two different group ids, which is what a "
                       "MIXED-VERSION archive looks like (the group-id formula "
                       "changed in v2.0.2, so a page re-encoded later does not join "
                       "its older siblings). Re-encode the split completely (e.g. "
                       "with --overwrite) to unify the ids: the current encoder "
                       "adopts the legacy id from the existing pages")
            _kept = (". The sources will be KEPT — the pages cannot be merged while "
                     "their group ids disagree (--allow-incomplete-groups overrides "
                     "that)")
        else:
            _advice = ("point the run at the folder holding every page to rebuild "
                       "the original")
            _kept = (". The sources will be KEPT — deleting them would lose the "
                     "missing page for good (--allow-incomplete-groups overrides "
                     "that)")
        logger.warning(
            f"Multi-page group is INCOMPLETE ({rec['why']}) | {rec['main'].name} | "
            f"group {rec['marker']} | decoding the pages that ARE here; {_advice}"
            + ("" if ALLOW_INCOMPLETE_GROUPS else _kept))


def collect_multipage_groups(jxls: list) -> dict:
    """Group JXLs that belong to the same multi-page TIFF.

    Returns a dict mapping the main JXL path to a sorted list of
    (jxl_path, page_idx, is_thumbnail, icc_inherited, subfiletype, grayscale, depth) tuples.

    Grouping is driven by the encoder's XMP marker, NOT by filename. Only files
    that carry a matching group marker are merged; every unmarked file becomes
    its own single-page group. This prevents independently-named files such as
    scan.jxl + scan_page2.jxl from being silently merged and, with --mode 8,
    from having a source deleted after an unintended merge.

    When RECONSTRUCT_MULTIPAGE is False, grouping is disabled entirely and each
    JXL is treated as a standalone page (page suffix still parsed only to keep
    output filenames stable).
    """
    groups: dict = {}
    # One run per process normally, but the wrapper's tests (and a second call
    # in the same interpreter) must not inherit a previous run's verdicts.
    _SKIPS.clear()
    _incomplete_groups.clear()
    _group_conflicts.clear()
    _mpg_marker_failures.clear()
    _unfaithful_decodes.clear()
    _degraded_decodes.clear()
    _reduced_codes.clear()
    _extrasamples_by_jxl.clear()
    _tifftags_by_jxl.clear()
    _page_ifd_tags.clear()
    _page_ifd_unread.clear()
    _dropped_pages_by_jxl.clear()
    _exif_inherited_jxls.clear()
    _unarchived_content_keys.clear()
    _codesum_tokens_by_jxl.clear()
    _CODESUM_NONE.clear()
    _METADATA_LEFT_OUT.clear()
    _reset_not_perfect()
    _METADATA_LEFT_OUT_FILES.clear()
    _METADATA_UNEXPECTED_FILES.clear()
    _tagbox_tokens_by_jxl.clear()
    _tagbox_file_page.clear()
    _pending_incomplete: list = []

    # Read markers first; they are needed even when reconstruction is disabled
    # so that per-file metadata (inheritance, grayscale, depth) is available.
    marker_map = _read_multipage_markers_batch(jxls)
    if _SKIP_DERIVED_INPUTS:
        _kept = [j for j in jxls if not (marker_map.get(str(j)) or {}).get('derived')]
        _n = len(jxls) - len(_kept)
        if _n:
            logger.info(f"Ignored {_n} derivative JXL(s) below the export marker (they carry a jxlphoto-derived marker: copies made from a master, not masters) — to process them, run mode 7 with --export-subfolder set to their folder")
        jxls = _kept
    for j in jxls:
        _es = (marker_map.get(str(j)) or {}).get('extrasamples')
        if _es:
            _extrasamples_by_jxl[os.path.normcase(str(j))] = _es
        _tt = (marker_map.get(str(j)) or {}).get('tifftags')
        # Round 123 (U-17, the owner's D-9 b): the page's large private tags
        # and Photoshop block ride in the tag box, read here in Python; a box
        # that cannot be read is the group's error when it is decoded
        # (_tifftag_extratags), never a TIFF without them.
        _box = _tagbox_tifftags(j)
        # The box and its mark must agree (the checker's M-2): a mark whose
        # box is gone, a box without its mark, other records than the mark
        # names -- the group's error, the JXL kept. A file the batch did not
        # answer is held by the delete gate (_mpg_marker_failures).
        _why = _tagbox_why(j)
        if _why and not any(c is None for c, _t, _p in _box):
            _box = [(None, None, _why)]
        if _box:
            _tt = list(_tt or []) + _box
        if _tt:
            _tifftags_by_jxl[os.path.normcase(str(j))] = _tt

    # Must carry every key _read_multipage_markers_batch produces: the callers
    # read the others by index, and a missing one here is a KeyError waiting for
    # whoever follows that pattern.
    _DEFAULT_INFO = {'group': None, 'inherited': False, 'subfiletype': 0, 'grayscale': False, 'depth': None, 'page': None, 'pages': None, 'thumb': False, 'srcsum': None, 'extrasamples': None, 'tifftags': None, 'derived': False}

    if not RECONSTRUCT_MULTIPAGE:
        for j in jxls:
            info = marker_map.get(str(j), _DEFAULT_INFO)
            # The thumbnail ROLE must come from a marker, never the name suffix
            # alone. _has_internal_markers used to be the guard here, but it is
            # true for ANY jxlphoto-* marker — and jxlphoto-depth is written to
            # every encoder output — so a normal single-page photo whose stem
            # ends in `_thumbnail` was decoded as a reduced-resolution page
            # (SubFileType=1, or skipped entirely under --thumbnail-handling
            # ignore). The suffix only decides for a legacy split page, which
            # carries jxlphoto-page/jxlphoto-group; a standalone with only
            # depth/grayscale is an ordinary photo (mirrors the reconstruction
            # branch below, which never lets the suffix decide for a standalone).
            is_thumb = (info['thumb']
                        or (_is_thumbnail_jxl(j)
                            and (info['thumb'] or info['page'] is not None
                                 or bool(info['group']))))
            groups[j] = [(j, 0, is_thumb, info['inherited'], info['subfiletype'], info['grayscale'], info['depth'])]
        return groups

    by_group: dict = {}
    # {group key: {declared page counts}} — see PAGES_PREFIX.
    by_group_total: dict = {}
    # {str(path): srcsum} — kept beside the entries for the same reason
    # by_group_total is: widening the entry tuple would touch every unpack site.
    srcsum_by_path: dict = {}
    standalone: list = []

    for j in jxls:
        info = marker_map.get(str(j), _DEFAULT_INFO)
        srcsum_by_path[str(j)] = info.get('srcsum')
        _stem, parsed_page, parsed_thumb = _parse_jxl_page_suffix(j.stem)
        if info['group']:
            # Page index and thumbnail role come from the MARKERS when present
            # (the encoder writes jxlphoto-page:/jxlphoto-thumb and they are
            # authoritative); the filename is only a fallback for files
            # encoded before those markers existed — it breaks for sources
            # named *_page<N> or *_thumbnail.
            if info['page'] is not None:
                page_idx = info['page']
                is_thumb = info['thumb']
            else:
                page_idx = parsed_page
                is_thumb = parsed_thumb
            # Group key is (folder, group_id), NOT just group_id: the id is a
            # hash of the SOURCE TIFF path, so two encodes of the same TIFF to
            # different folders share it. Merging across folders would produce
            # one TIFF with duplicated pages — and mode 8 would then delete
            # every copy after validating a single output. Pages of a genuine
            # split are always written to the same folder by the encoder.
            _gkey = (str(j.parent), info['group'])
            by_group.setdefault(_gkey, []).append((j, page_idx, is_thumb, info['inherited'], info['subfiletype'], info['grayscale'], info['depth']))
            # Kept beside the entries rather than inside them: every
            # unpack site of an entry tuple would otherwise have to widen.
            if info.get('pages'):
                by_group_total.setdefault(_gkey, set()).add(info['pages'])
        else:
            # Standalone (no group marker): never treat as thumbnail based on
            # the filename alone — grouping is marker-based, and so is the
            # thumbnail role. A third-party *_thumbnail.jxl must decode as a
            # normal full image (not be skipped by --thumbnail-handling ignore
            # or tagged subfiletype=1).
            standalone.append((j, parsed_page, False, info['inherited'], info['subfiletype'], info['grayscale'], info['depth']))


    # Marked groups: reconstruct multi-page TIFFs
    for _marker, entries in by_group.items():
        # Demote duplicate (page_idx, is_thumbnail) entries to standalone:
        # they mean two marker-carrying copies ended up in the SAME folder
        # (e.g. photo.jxl plus a renamed copy), which is not a valid group.
        seen_keys = set()
        unique_entries = []
        for e in sorted(entries, key=lambda e: (e[1], e[2], str(e[0]))):
            k = (e[1], e[2])
            if k in seen_keys:
                logger.warning(f"Duplicate page marker in group; decoding as standalone | {e[0].name}")
                if e[2]:
                    # A demoted THUMBNAIL becomes the only page of its own
                    # output TIFF. Keeping is_thumb would tag that primary
                    # image subfiletype=1 (reduced-resolution), which some
                    # readers then hide — decode it as a full page, and drop
                    # the subfiletype=1 that only ever described the
                    # reduced-resolution role.
                    e = (e[0], e[1], False, e[3],
                         0 if e[4] == 1 else e[4], e[5], e[6])
                standalone.append(e)
                continue
            seen_keys.add(k)
            unique_entries.append(e)
        if not unique_entries:
            continue
        entries = unique_entries

        # MORE members than the split recorded. Not a truncated group — the
        # opposite: files that do not belong here are being pulled in. Merging
        # them writes a TIFF carrying a page from a different encode, and every
        # downstream check passes because that TIFF is structurally valid.
        # Resolve it if the evidence allows, and refuse to merge if it does not.
        _declared_now = {n for n in by_group_total.get(_marker, set()) if n}
        if len(_declared_now) == 1:
            _dn = next(iter(_declared_now))
            if len(entries) > _dn:
                _kept, _orphans = _split_group_by_srcsum(entries, _dn, srcsum_by_path)
                if _kept is not None:
                    logger.warning(
                        f"Multi-page group has {len(entries)} member(s) but the split "
                        f"recorded {_dn} | group {_marker[1]} | "
                        f"{', '.join(sorted(e[0].name for e in _orphans))} "
                        f"came from a different encode of the same source (leftovers of "
                        f"an earlier split) and will be decoded on their own. Delete "
                        f"them once you have checked them.")
                    entries = _kept
                    standalone.extend(_orphans)
                else:
                    _names = ", ".join(sorted(e[0].name for e in entries))
                    _reason = (f"the split recorded {_dn} page(s) but {len(entries)} "
                               f"carry its group id, and nothing distinguishes the "
                               f"members from leftovers of an earlier split")
                    logger.error(
                        f"REFUSING to merge multi-page group {_marker[1]} ({_reason}) | "
                        f"{_names} | each one is decoded on its own instead, so no TIFF "
                        f"is written with a page that may not belong to it. Move the "
                        f"leftovers out of the folder and run again.")
                    _group_conflicts.append((str(entries[0][0]), _reason))
                    standalone.extend(entries)
                    continue

        # Prefer a real page 0 as the main/anchor; fall back to lowest real page,
        # then lowest page overall. Thumbnails are never chosen as main.
        real_page0 = [e for e in entries if e[1] == 0 and not e[2]]
        if real_page0:
            main_entry = real_page0[0]
        else:
            real_entries = [e for e in entries if not e[2]]
            if real_entries:
                main_entry = min(real_entries, key=lambda e: e[1])
            else:
                main_entry = min(entries, key=lambda e: e[1])
        main_jxl = main_entry[0]
        # Is every page of this split actually here? The decode of a partial
        # group still produces a VALID TIFF — of fewer pages — so no downstream
        # check can notice, and --delete-source would then destroy the JXLs that
        # DID arrive, leaving the missing page nowhere at all. Say so, and mark
        # the group so the delete gate can refuse (see process_group).
        entries_sorted = sorted(entries, key=lambda e: e[1])
        _declared = {n for n in by_group_total.get(_marker, set()) if n}
        _why_incomplete = None
        _disagree = len(_declared) > 1
        if _disagree:
            # The members disagree about how big the split was. Something is
            # wrong here that this code cannot resolve: fail closed.
            _why_incomplete = (f"its pages disagree about the size of the split "
                               f"({sorted(_declared)})")
        elif _declared:
            _n = next(iter(_declared))
            # Only "fewer than recorded" can still reach here: a group with MORE
            # members than the split declared was either resolved down to
            # exactly _n above, or refused outright and never became a group.
            if len(entries_sorted) < _n:
                _pages = ", ".join(str(e[1]) for e in entries_sorted)
                _why_incomplete = (f"the split recorded {_n} page(s), and only "
                                   f"{len(entries_sorted)} are here (page {_pages})")
        elif len(entries_sorted) == 1 and entries_sorted[0][1] != 0:
            # No recorded count: an archive written before jxlphoto-pages
            # existed. A single member that is not page 0 is still provably a
            # fragment, and saying so needs no count.
            #
            # NOTHING MORE can be inferred without one. In particular a GAP in
            # the page numbers is NOT evidence of a missing page:
            # --thumbnail-mode exclude drops the thumbnail and leaves the real
            # pages on their ORIGINAL indices, so a scan of [real, thumb, real]
            # archives completely and correctly as pages {0, 2}. Reading that as
            # incomplete would refuse the most common film-scan shape there is.
            _why_incomplete = (f"only page {entries_sorted[0][1]} of the split is "
                               f"present, and this archive records no page count")
        if _why_incomplete:
            _incomplete_groups[os.path.normcase(str(main_jxl))] = (
                "inconsistent" if _disagree else "truncated")
            # Logging is deferred to _emit_incomplete_warnings: the right
            # advice for a TRUNCATED group depends on what the OTHER groups in
            # the folder look like (mixed-version archives fragment one split
            # into several groups that each look truncated on their own).
            _pending_incomplete.append({
                'main': main_jxl, 'why': _why_incomplete, 'disagree': _disagree,
                'marker': _marker[1], 'entries': entries_sorted,
                'declared': next(iter(_declared)) if len(_declared) == 1 else None,
            })
        groups[main_jxl] = entries_sorted

    _emit_incomplete_warnings(_pending_incomplete, srcsum_by_path)

    # Standalone files: one single-page group each
    for entry in standalone:
        groups[entry[0]] = [entry]

    return groups

# ═══════════════════════════════════════════════════════════════════════════════
# ARGUMENT PARSING AND MAIN
# ═══════════════════════════════════════════════════════════════════════════════

# Every run-scoped global main() assigns. It assigns them ONE-WAY (a CLI flag
# only ever moves a setting in one direction), so a second main() in the same
# process — the test suite, the wrapper's in-process helpers, anything that
# imports this module — inherited the first run's arming: a plain run after
# `--delete-source` stayed armed (D-1), and the same holds for every name
# below. main() now records the pre-run value of each name AFTER the restore
# below and restores the recorded deltas at the next entry, so a run starts
# with exactly the values it was entered with, never with a previous run's.
# (Deliberately a transaction record rather than a freeze of import-time
# values: a module setting edited after import — tests, in-process config —
# is a config change, not a leak, and must survive a later run with no flag.)
_LINKS = None               # the links of this run, in modes 6 and 7 (_common._RunLinks)
_RUN_ASSIGNABLE = (
    "OVERWRITE", "DELETE_SOURCE", "DELETE_SKIPPED", "ALLOW_INCOMPLETE_GROUPS",
    "PROVENANCE_CHECK", "OVERWRITE_GUARD", "UNDATED_OTHER_SCENE", "DELETE_CONFIRM",
    "EXPORT_JXL_SUBFOLDER", "DEPTH_POLICY",
    "USE_MATRIX_MODE", "FORCE_BASIC_MODE", "FORCE_NONE_MODE",
    "CLEANUP_XMP_ICC_MARKER", "DJXL_OUTPUT_DEPTH", "TIFF_COMPRESSION",
    "TEMP2_DIR", "EXPORT_MARKER", "EXCLUDE_FOLDERS", "ADD_JPEG_PREVIEW",
    "THUMBNAIL_HANDLING", "THUMBNAIL_SUFFIX", "RECONSTRUCT_MULTIPAGE",
    "EXIFTOOL_IGNORE_MINOR",
)
# {global name: value BEFORE the last run that changed it}. Consumed (and
# cleared) by main() at entry; nothing else touches it.
_prev_run_globals: dict = {}

def _plan_touches_sources(tasks) -> bool:
    """(#432, ported from the transcoder and the recompressor) Would THIS plan
    actually delete anything?

    The confirmation used to be charged for every --delete-source run, plan or
    no plan: a no-TTY re-run of an already-archived folder was asked for a
    token it could not answer, exited 3, and would exit 3 FOREVER — all
    without a single deletion pending.

    The mirror of the delete gate's own logic: every group that will be
    WRITTEN deletes its sources on ok; a skipped group is deleted only
    through --delete-skipped's gate. Everything uncertain, however, counts as
    a reason to ask (a refusal later still means the user wanted deletion).
    One exception is KNOWN, not uncertain: --matrix's gate keeps EVERY source
    (it decodes through PPM and cannot prove alpha reached the TIFF), so a
    matrix plan can never delete.
    """
    if USE_MATRIX_MODE:
        return False
    for task in tasks:
        if not _would_skip_group(task["entries"], task["final_tiff"]):
            return True        # will be written; the delete gate deletes on ok
        if DELETE_SKIPPED:
            return True        # subject to the --delete-skipped gate below
    return False


def build_parser():
    """The command line (--flags only; main() validates and applies them).
    Its own function so the wrapper can check an expert flag against it
    (parse_known_args) before a run, and a test can compare it with the
    documentation."""
    parser = argparse.ArgumentParser(
        description="JPEG XL to TIFF converter with ICC preservation",
        allow_abbrev=False,     # a shortened flag is an error (v2.30.0)
        epilog="""
Decode modes:
  Roundtrip (default with XMP ICC) - djxl auto + original ICC from XMP
  Basic (default with native ICC) - djxl auto + ICC from JXL (if present)
  None (--none) - djxl auto only, no ICC handling
  Matrix (--matrix) - linear decode + LittleCMS transform

Modes:
  0 = In-place (default)
  1 = Subfolder (converted_tiff/)
  2 = Flat output directory
  3 = Subfolder (TIFF_16bits/)
  4 = Rename folder (JXL->TIFF)
  5 = Sibling folder
  6 = EXPORT marker full hierarchy
  7 = EXPORT marker only inside
  8 = In-place recursive + delete source option

Examples:
  %(prog)s photo.jxl                    # Auto mode
  %(prog)s photo.jxl --matrix           # Force Matrix mode
  %(prog)s folder/ --workers 8          # Batch conversion
  %(prog)s folder/ --mode 1             # Subfolder output
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--version", action="version",
                        version=f"{TOOLKIT_NAME} {TOOLKIT_VERSION}")
    parser.add_argument("input", type=Path, help="Input JXL file or directory")
    parser.add_argument("output", nargs="?", type=Path, default=None,
                      help="Output directory (mode 0, 2)")
    parser.add_argument("--mode", type=int, default=0, choices=range(9),
                      help="Output path mode (0-8)")
    parser.add_argument("--workers", type=int, default=min(os.cpu_count() or 4, 16),
                      help="Number of parallel workers")
    parser.add_argument("--overwrite", action="store_true",
                      help="Overwrite existing files")
    parser.add_argument("--sync", action="store_true",
                      help="Only reconvert if JXL is newer than TIFF")

    # Decode mode flags
    parser.add_argument("--matrix", action="store_true", dest="use_matrix",
                      help="Use Matrix decode mode (linear + LittleCMS)")
    parser.add_argument("--basic", action="store_true", dest="force_basic",
                      help="Force Basic mode (djxl auto + native ICC from JXL)")
    parser.add_argument("--none", action="store_true", dest="force_none",
                      help="Force None mode (djxl auto, no ICC handling): no profile, no "
                           "XMP, only a mark that the TIFF is a reduced copy")

    # ICC options
    parser.add_argument("--target-icc", type=str, default=None,
                        help="Convert to specific ICC profile. Can be a file path or built-in: sRGB")
    parser.add_argument("--no-icc-cleanup", action="store_true", dest="no_icc_clean",
                      help="Keep the JXL's ICC copy in the TIFF's XMP "
                           "(jxlphoto-iccprofile token; ICC:base64 in "
                           "CreatorTool for JXLs written up to v2.18.x)")

    # Output options
    parser.add_argument("--depth", type=int, choices=[8, 16], default=None,
                      help="Output bit depth")
    parser.add_argument("--compression", choices=["zip", "lzw", "none", "uncompressed"], default=None,
                      help="TIFF compression")
    parser.add_argument("--clean-staging", action="store_true",
                        help="Before converting, delete staging leftovers from EARLIER "
                             "runs (failed outputs kept for inspection). Files touched in "
                             "the last hour are left alone: a concurrent run may own them")
    parser.add_argument("--staging", type=str, default=None,
                        help="Staging directory for output files")
    parser.add_argument("--export-marker", type=str, default=None,
                        help="Folder name marker for modes 6/7 (default: script setting EXPORT_MARKER)")
    parser.add_argument("--exclude-folders", default=None,
                        help="';'-separated folder NAMES skipped during discovery (default: script "
                             "setting EXCLUDE_FOLDERS; given empty: none), in every "
                             "mode. Segment match (case-insensitive), evaluated relative to "
                             "the input folder: '_EXPORT' skips any <input>\\...\\_EXPORT\\... "
                             "tree but never 'My_EXPORT_photos', and never a folder above the "
                             "input — pointing the input AT an excluded name still works. "
                             "Names only: entries containing '\\' or '/' are rejected.")
    parser.add_argument("--keep-folders", action="store_true",
                        help=_common.KEEP_FOLDERS_HELP)
    parser.add_argument("--delete-source", action="store_true",
                        help="Delete source JXLs after successful decode. Works in EVERY "
                             "mode, not just 8. IRREVERSIBLE")
    parser.add_argument("--provenance", type=str, default=None,
                        choices=["path", "content"],
                        help="How an EXISTING output is matched to the source it "
                             "would replace or certify. Every run refuses to overwrite "
                             "a TIFF whose marker names DIFFERENT JXLs (and the smart "
                             "sync never treats one as up to date); with "
                             "--delete-source in modes 2/4/5/6/7 every existing output "
                             "must also prove it came from these JXLs. "
                             "path (default, free) compares the recorded LOCATION; "
                             "content also accepts matching source bytes, so it "
                             "survives MOVED folders at the cost of reading each "
                             "source. A mismatch fails closed.")
    parser.add_argument("--no-overwrite-guard", action="store_true",
                        help="Allow overwriting an existing output whose provenance "
                             "marker names a DIFFERENT source (a renamed or moved "
                             "folder, or another photo with the same name). Each such "
                             "overwrite is logged. For libraries whose sources are "
                             "never deleted; refused together with --delete-source. "
                             "Same as OVERWRITE_GUARD = False.")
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
    parser.add_argument("--exiftool-ignore-minor", action="store_true",
                        help="Decode a JXL whose maker notes exiftool cannot parse "
                             "(an old phone's JPEG, say): by default such a file is an "
                             "ERROR, because exiftool refuses to write the TIFF. With "
                             "this, exiftool runs with -m and carries that block over "
                             "AS IT IS, without checking it; the rest of the metadata "
                             "is copied as usual. Refused together with "
                             "--delete-source. Same as EXIFTOOL_IGNORE_MINOR = True.")
    parser.add_argument("--delete-skipped", action="store_true",
                        help="[with --delete-source] Also delete sources whose output "
                             "ALREADY EXISTS (reported as SKIP), so a decode interrupted "
                             "between the write and the unlink can be finished without "
                             "re-decoding everything. Never acts on the timestamp alone: "
                             "the output must exist, pass the integrity check, carry "
                             "a provenance marker naming these sources and a pixel "
                             "record its pixels still match — a mismatch, an unreadable "
                             "marker or no pixel record (a TIFF decoded before v2.8.1) "
                             "keeps them.")
    parser.add_argument("--allow-incomplete-groups", action="store_true",
                        help="[with --delete-source] Delete the JXLs of a multi-page "
                             "split even when pages of it are MISSING. By default those "
                             "sources are KEPT: the TIFF built from the pages that did "
                             "arrive is a VALID file, so nothing downstream can tell it "
                             "is short, and once the JXLs are gone the missing page has "
                             "nowhere to come from. Use this when the missing page is "
                             "already lost for good and you want the archive finished "
                             "anyway. It never changes what is DECODED — an incomplete "
                             "group is decoded, and named in a warning, either way.")
    parser.add_argument("--delete-confirm-off", action="store_true",
                        help="Skip the interactive delete confirmation. For automation/"
                             "wrappers that already asked the user.")
    parser.add_argument("--export-subfolder", type=str, default=None,
                        help="[Mode 7] Only process JXLs inside this subfolder of the "
                             "export marker (default: script setting EXPORT_JXL_SUBFOLDER, "
                             "empty = all subfolders). Overrides EXPORT_JXL_SUBFOLDER.")
    parser.add_argument("--links", metavar="FILE", default=None, help=_common.LINKS_HELP)
    parser.add_argument("--link", nargs=3, action=_common._LinkAnswer, default=None,
                        metavar=("leave", "LINK", "PLACE"), help=_common.LINK_HELP)
    parser.add_argument("--dry-run", action="store_true",
                      help="Preview operations without converting")
    parser.add_argument("--summary-json", action="store_true",
                        help="Print one machine-readable line at the end, ##JXLSUM## {...}, "
                             "for a program to read (the wizard's folder list reads it)")
    parser.add_argument("--serve", action="store_true",
                        help="Serve mode, for a program that converts many files one at "
                             "a time (photo-backup): read one job per line on stdin (JSON: "
                             "id, input, output), run each like a single call with the "
                             "other options of this command line, answer one JSON line per "
                             "job on stdout. Never deletes. See the README.")
    parser.add_argument("--no-preview", action="store_true",
                      help="Skip JPEG preview generation (smaller TIFF files)")
    parser.add_argument("--thumbnail-handling", type=str, default=None,
                        choices=["ignore", "include", "generate"],
                        help="How to handle _thumbnail.jxl files when reconstructing multi-page TIFFs (default: include)")
    parser.add_argument("--thumbnail-suffix", type=str, default=None,
                        help="Suffix used to identify thumbnail JXLs (default: _thumbnail)")
    parser.add_argument("--no-reconstruct-multipage", action="store_true",
                        help="Disable multi-page reconstruction; decode every JXL to its own TIFF. "
                             "(Only marker-tagged split files are ever merged; this fully disables even that.)")
    parser.add_argument("--depth-policy", type=str, default=None,
                        choices=["force16", "preserve_thumbnails", "preserve_original"],
                        help="Bit depth policy per page: preserve_original = keep each "
                             "page's original bit depth (default: DEPTH_POLICY); "
                             "force16 = always 16-bit; "
                             "preserve_thumbnails = 8-bit only for thumbnails originally 8-bit. "
                             "Pages without a depth marker fall back to 16-bit.")
    return parser


_work_dir_problem = _common._work_dir_problem
_percent_temp_problem = _common._percent_temp_problem
_work_dir_in_input_problem = _common._work_dir_in_input_problem
_long_temp_problem = _common._long_temp_problem


def _configure_run(parser, args, _pre_run_globals):
    """The configuration step of main(), moved here unchanged (refactor plan 261113, A3):
    the flags into the run's settings, the command-line checks, the record of
    what this run changed (_prev_run_globals), the log and the tools."""
    global ADD_JPEG_PREVIEW, ALLOW_INCOMPLETE_GROUPS, CLEANUP_XMP_ICC_MARKER
    global DELETE_CONFIRM, DELETE_SKIPPED, DELETE_SOURCE, DEPTH_POLICY, DJXL_OUTPUT_DEPTH
    global EXCLUDE_FOLDERS, EXIFTOOL_IGNORE_MINOR, EXPORT_JXL_SUBFOLDER, EXPORT_MARKER
    global FORCE_BASIC_MODE, FORCE_NONE_MODE, OVERWRITE, OVERWRITE_GUARD, PROVENANCE_CHECK
    global RECONSTRUCT_MULTIPAGE, TEMP2_DIR, THUMBNAIL_HANDLING, THUMBNAIL_SUFFIX
    global TIFF_COMPRESSION, USE_MATRIX_MODE
    if not args.input.exists():
        parser.error(f"input path does not exist: {args.input}")

    if args.workers < 1:
        parser.error("--workers must be >= 1")

    # Modes 6/7 scan a folder tree for the EXPORT marker; rglob() over a FILE
    # yields nothing, so a single-file input silently found 0 files and exited 0.
    if args.mode in (6, 7) and args.input.is_file():
        parser.error(f"--mode {args.mode} needs a DIRECTORY: it scans the folder "
                     f"tree for the export marker. Got a file. "
                     f"Use --mode 0 or 8 for a single file.")

    # Validate the temp dir up front: a bad TEMP_DIR would otherwise crash a
    # worker mid-batch (TemporaryDirectory(dir=TEMP_DIR)).
    #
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

    # Value validations that must run BEFORE the flag assignments below: a
    # parser.error raised after a one-way assignment would exit before the D-1
    # delta record at the end of this block, and the change would leak into the
    # next in-process run. Every parser.error reachable from here fires ahead
    # of the writes.
    _excluded = _common._run_exclude_names(_G, parser, args)
    if args.thumbnail_suffix is not None and not args.thumbnail_suffix.strip():
        parser.error("--thumbnail-suffix must not be empty")
    if not args.staging and TEMP2_DIR is not None:
        # The script-set TEMP2_DIR was never validated — only --staging was,
        # above — so a bad path in the setting crashed mid-run at
        # staging_dir.mkdir with a raw traceback instead of the clean
        # parser.error every other directory gets.
        _check_dir(TEMP2_DIR, "TEMP2_DIR")

    # Apply globals
    if args.sync:
        OVERWRITE = "smart"
    elif args.overwrite:
        OVERWRITE = True

    if args.delete_source:
        DELETE_SOURCE = True
    _why = _common._aside_input_problem(args.input, DELETE_SOURCE, output=args.output)
    if _why:
        parser.error(_why)
    if args.keep_folders:
        _why = _common._keep_folders_problem(args.mode, args.input, args.output, DELETE_SOURCE)
        if _why:
            parser.error(_why)
    if args.delete_skipped:
        DELETE_SKIPPED = True
    if args.allow_incomplete_groups:
        ALLOW_INCOMPLETE_GROUPS = True
    if args.provenance is not None:
        PROVENANCE_CHECK = args.provenance
    if args.no_overwrite_guard:
        OVERWRITE_GUARD = False
    _common._set_undated(_G, parser, args)
    if args.exiftool_ignore_minor:
        EXIFTOOL_IGNORE_MINOR = True
    if args.delete_confirm_off:
        DELETE_CONFIRM = False
    if args.export_subfolder is not None:
        EXPORT_JXL_SUBFOLDER = args.export_subfolder

    if args.depth_policy:
        DEPTH_POLICY = args.depth_policy

    if args.use_matrix:
        USE_MATRIX_MODE = True
    if args.force_basic:
        FORCE_BASIC_MODE = True
    if args.force_none:
        FORCE_NONE_MODE = True

    if args.no_icc_clean:
        CLEANUP_XMP_ICC_MARKER = False

    if USE_MATRIX_MODE and not ImageCms:
        print("WARNING: Matrix mode requested but ImageCms unavailable. Install with: pip install Pillow --upgrade")

    if FORCE_NONE_MODE and DELETE_SOURCE:
        # D2 (2026-10-08 audit): --none writes no colour profile and no
        # XMP/IPTC — a degraded copy, never a replacement for the master. The
        # transcoder refuses a derivative + --delete-source the same way.
        parser.error("--none writes no colour profile and no XMP/IPTC, so the TIFF "
                     "is not a copy of the master: it cannot be combined with "
                     "--delete-source")

    if args.target_icc and not USE_MATRIX_MODE:
        # P-32 (the owner's call, 2026-11-30): it used to be a warning and the
        # run decoded without the profile asked for.
        parser.error("--target-icc applies only with --matrix")

    if args.depth:
        DJXL_OUTPUT_DEPTH = args.depth
    if args.compression:
        TIFF_COMPRESSION = args.compression
    if args.staging:
        TEMP2_DIR = args.staging
    # NOTE: --clean-staging is applied after setup_logger() below (it must be
    # auditable, and it must not run on a dry run).
    # Explicitly empty (--export-marker "") is honored: an empty marker
    # matches nothing (fail closed, see _marker_matches). `if args.export_marker:`
    # kept the script default instead (bug #433's decoder twin, round 43).
    if args.export_marker is not None:
        EXPORT_MARKER = args.export_marker

    EXCLUDE_FOLDERS = _excluded
    if args.no_preview:
        ADD_JPEG_PREVIEW = False
    if args.thumbnail_handling is not None:
        THUMBNAIL_HANDLING = args.thumbnail_handling
        if THUMBNAIL_HANDLING == "generate":
            THUMBNAIL_HANDLING = "include"
    if args.thumbnail_suffix is not None:
        THUMBNAIL_SUFFIX = args.thumbnail_suffix
    if getattr(args, "no_reconstruct_multipage", False):
        RECONSTRUCT_MULTIPAGE = False

    # (D-1) The assignments above are one-way; record which run-scoped
    # globals actually CHANGED so the next entry in this process can restore
    # them. Kept here — before every return/exit of main() — so even a dry
    # run or an empty folder leaves no arming behind.
    for _name in _RUN_ASSIGNABLE:
        if globals()[_name] != _pre_run_globals[_name]:
            _prev_run_globals[_name] = _pre_run_globals[_name]

    log_file = setup_logger()

    # Sweep the EFFECTIVE staging dir, and only here: before setup_logger() the
    # module logger has no handler, so every line of the sweep report was
    # dropped. Never on a dry run either — the leftovers are failed outputs
    # deliberately kept for inspection, and a simulation must not touch disk.
    if args.clean_staging:
        if TEMP2_DIR is None:
            logger.warning("--clean-staging: no staging directory configured; nothing to clean")
        elif args.dry_run:
            logger.info("--clean-staging: skipped (dry run); re-run without --dry-run to sweep")
        else:
            _clean_staging(TEMP2_DIR)

    # Rule 2: the guard off PLUS a delete is the exact combination that lost
    # photos — the only copy of another photo overwritten, then its source
    # deleted. Refused before any conversion.
    if not OVERWRITE_GUARD and DELETE_SOURCE:
        logger.error("The overwrite guard is off (--no-overwrite-guard or "
                     "OVERWRITE_GUARD = False) and this run deletes sources "
                     "(--delete-source). That combination can overwrite the only "
                     "copy of another photo and then delete the file that could "
                     "rebuild it, so it is refused. Turn the guard back on for "
                     "delete runs.")
        sys.exit(2)

    # -m lets exiftool write metadata it could not check: never behind a delete.
    if EXIFTOOL_IGNORE_MINOR and DELETE_SOURCE:
        logger.error("exiftool is told to ignore minor errors (--exiftool-ignore-minor "
                     "or EXIFTOOL_IGNORE_MINOR = True) and this run deletes sources "
                     "(--delete-source). A JXL would be deleted behind a TIFF whose "
                     "maker notes nobody checked, so the combination is refused. Decode "
                     "without the delete, look at those TIFFs, then delete.")
        sys.exit(2)
    if EXIFTOOL_IGNORE_MINOR:
        logger.warning("exiftool runs with -m (--exiftool-ignore-minor): it writes past "
                       "errors it calls minor, and maker notes it cannot parse reach the "
                       "TIFF as they are, unchecked")

    # Required tools first: a missing djxl/exiftool must be one clear message,
    # not N cryptic per-file errors (and, for exiftool, not a silent downgrade
    # to standalone pages).
    # (No "--provenance has no effect without --delete-source" warning any
    # more: the main() provenance block below checks every output this run is
    # about to OVERWRITE, in every mode, and the smart sync's marker check
    # reads PROVENANCE_CHECK too.)
    if ALLOW_INCOMPLETE_GROUPS and not DELETE_SOURCE:
        logger.warning("--allow-incomplete-groups has no effect without --delete-source: "
                       "it only lifts a gate in front of the deletion. Incomplete groups "
                       "are decoded either way.")
    elif ALLOW_INCOMPLETE_GROUPS:
        logger.warning(
            "--allow-incomplete-groups is ON: a multi-page split with pages MISSING will "
            "have its remaining JXLs DELETED after the short TIFF is written. The missing "
            "page cannot be recovered afterwards. Each affected group is named in the "
            "INCOMPLETE warnings below, as the run reaches it.")

    if DELETE_SKIPPED and not DELETE_SOURCE:
        logger.warning("--delete-skipped has no effect without --delete-source: it only "
                       "widens which sources the deletion covers. Nothing will be deleted.")
    elif DELETE_SKIPPED:
        # This script has no pixel-level verify (see the DELETE_SKIPPED note),
        # so the structural check is the whole gate. Say so rather than let the
        # flag read as strong as the encoder's.
        # (X5 of the 2026-10-08 audit: "a TIFF that came from different JXLs
        # with the same name would pass" was untrue since D-2 — the gate
        # requires the TIFF's provenance marker to name THESE JXLs.)
        logger.warning(
            "--delete-skipped: sources whose TIFF already exists will be deleted once "
            "that TIFF carries the provenance marker of THESE JXLs, its pixels still "
            "match the pixel record this decoder wrote, and it passes the structural "
            "check. A TIFF without a pixel record (decoded before v2.8.1) keeps its "
            "JXLs: decode it again with --overwrite.")

    _check_external_tools(dry_run=args.dry_run)
    _warn_if_libjxl_too_old("djxl")
    _warn_if_temp_path_long()       # R8b: only a warning

    if ADD_JPEG_PREVIEW:
        try:
            import imagecodecs  # noqa: F401
        except ImportError:
            # The preview page is JPEG-compressed, so tifffile needs
            # imagecodecs to READ it back. Without it every output fails the
            # post-write integrity check and is deleted as a partial — with
            # an error that blames the TIFF, not the missing package.
            logger.warning("ADD_JPEG_PREVIEW is on but imagecodecs is not installed: "
                           "the integrity check cannot decode the JPEG preview page and "
                           "every output will fail it. Install imagecodecs "
                           "(pip install imagecodecs) or pass --no-preview.")

    # Warnings that must go to the configured log file
    if args.thumbnail_handling == "generate":
        logger.warning("--thumbnail-handling=generate is not yet implemented; falling back to include behavior")
    return log_file


def _output_root(args):
    """The root resolve_output gets: the output positional, else the input
    folder (a single JXL's own folder). One answer for _find_sources and
    _planned_output. Mode 2's mkdir is deferred until after the dry-run
    check — a simulation must not create folders on disk."""
    if args.input.is_file():
        return args.output or args.input.parent
    return args.output or args.input


def _find_sources(args):
    """Which JXLs this run takes and the output root, per mode: moved out of
    main() unchanged (refactor plan 261113, A3). One place that answers
    "which files", for the wrapper to ask later (C1)."""
    single_file = args.input.is_file()
    _common._links_begin(_G, args)
    if single_file:
        jxls = [args.input]
    else:
        if args.mode in (0, 1):
            jxls = find_jxls_flat(args.input)      # flat — subfolders not touched
        elif args.mode == 6:
            jxls = find_jxls_mode6(args.input)
        elif args.mode == 7:
            jxls = find_jxls_mode7(args.input)
        else:
            jxls = find_jxls_recursive(args.input)
    jxls, = _common._links_settle(_G, [(jxls, lambda f: _planned_output(f, args))],
                                  lambda f: _takes_name(f, args))
    return single_file, jxls, _output_root(args)


def _takes_name(f: Path, args) -> bool:
    """Would modes 6 and 7 take a JXL of this name, were it there? For what lies behind a link."""
    return (_common._takes_jxl_name(_G, f, args) and _planned_output(f, args) is not None
            and not _path_excluded_below_root(f, args.input, EXCLUDE_FOLDERS))


def _planned_output(naming_path: Path, args):
    """Where a run with these arguments writes the TIFF named after
    `naming_path`, or None when the mode leaves it out (outside the export
    marker or the mode-7 subfolder). main() passes each page group's naming
    path (_group_naming_path: the group comes from the markers); the
    wrapper's collision scan passes each JXL itself, the approximation it has
    always made, because grouping reads every file's markers (refactor C1).
    Needs args.input, args.output and args.mode; the marker and folder
    settings are this module's globals.

    Modes 6/7 anchor the export marker at or below the INPUT (#601, as the
    finders and the encoder do), never at the output folder: given an output
    positional, a 'Lightroom_Export' above the library anchored there and
    the TIFF landed in Lightroom_Export/16B_TIFF/<the library's path>."""
    single_file = args.input.is_file()
    if args.mode in (6, 7):
        root = args.input.parent if single_file else args.input
    elif args.mode == 2 and args.output is not None:
        root = _common._kept_root(naming_path, args, single_file)
    else:
        root = _output_root(args)
    return resolve_output(naming_path, args.mode, root, single_file=single_file)


def _planned_sources(args, read_markers=True) -> list:
    """The JXLs this script's finders give for these arguments (_find_sources):
    what the wrapper counts before a run, asking this script instead of
    copying its rules (refactor C1). The run leaves out the derivatives of
    modes 6/7 later, by their markers (#602); this list still holds them, as
    the wrapper's count always did. A FILE in modes 6/7 takes nothing: the
    run refuses it (exit 2, _configure_run; #667). Needs args.input,
    args.output and args.mode; the marker and folder settings are this
    module's globals. read_markers: the recompressor's switch; this list
    reads no marker."""
    if args.mode in (6, 7) and args.input.is_file():
        return []
    return list(_find_sources(args)[1])


def _planned_pairs(args, read_markers=True) -> list:
    """(JXL, the TIFF named after it) for each JXL _planned_sources gives,
    the ones modes 6/7 leave out dropped: what the wrapper's collision scan
    asks (refactor C1), each JXL standing for its own page group, the
    approximation the scan has always made (_planned_output)."""
    pairs = []
    for f in _planned_sources(args, read_markers):
        out = _planned_output(f, args)
        if out is not None:
            pairs.append((f, out))
    return pairs


# The label of --summary-json for them, in the dry run and in the real one.
_REFUSED_MASTERS = "Refused (existing TIFF is an original master)"


def main():
    # Every module global this function assigns (D-1). Declared as one block at
    # the top so no assignment can ever textually precede its declaration when
    # the validation order below changes.

    _minor_metadata_failures.clear()        # per run
    _minor_metadata_unchecked.clear()
    _EDITED_REPLACED.clear()                # per run (A-059's recap)
    _UNOPENABLE_NAMES_SAID.clear()          # per run (A-098)
    _utf8_console()      # before argparse prints anything (#661)
    parser = build_parser()
    args = parser.parse_args()
    if args.serve:
        parser.error("--serve runs the serve loop: start the script itself with it")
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

    # (Round 43, D-1 class fix) Restore whatever a PREVIOUS main() call in
    # this process assigned, so every run starts from the settings as the
    # module was entered with — never from a previous run's flags. Record the
    # pre-run values now; the deltas are stored right after the assignments.
    for _name, _val in _prev_run_globals.items():
        globals()[_name] = _val
    _prev_run_globals.clear()
    globals()["_LINKS"] = None      # set by the search (_links_begin), so none of these
    _pre_run_globals = {n: globals()[n] for n in _RUN_ASSIGNABLE}

    log_file = _configure_run(parser, args, _pre_run_globals)

    # Mode 8 delete confirmation happens AFTER the dry-run block below, so a
    # simulation never asks for the deletion token (consistent with the
    # encoder and transcoder).

    _overwrite_str = "sync" if args.sync else ("yes" if args.overwrite else ("smart" if OVERWRITE == "smart" else ("yes" if OVERWRITE else "no")))
    logger.info(f"Mode: {args.mode} | Depth: {DJXL_OUTPUT_DEPTH} | "
                f"Compression: {TIFF_COMPRESSION} | Workers: {args.workers}")
    logger.info(f"Matrix: {USE_MATRIX_MODE} | Basic: {FORCE_BASIC_MODE} | None: {FORCE_NONE_MODE} | "
                f"Overwrite: {_overwrite_str} | Thumbnail: {THUMBNAIL_HANDLING}")
    logger.info(f"Input: {args.input}")
    if not OVERWRITE_GUARD:
        logger.warning("Overwrite guard OFF: an existing output made from another "
                       "source path is overwritten (and logged) instead of refused.")
    _common._log_undated(_G)

    # Collect files
    single_file, jxls, output_root = _find_sources(args)

    # Mode 1 always writes to <source folder>/converted_tiff/, so an output
    # positional is silently discarded (same rule as the encoder).
    if args.mode == 1 and args.output is not None:
        logger.warning(f"--mode 1 ignores the output folder ({args.output}): "
                       f"outputs go to <source folder>/{CONVERTED_TIFF_FOLDER}/. "
                       f"Use --mode 2 to write everything into one folder.")

    logger.info(f"Files found: {len(jxls)}")

    if len(jxls) == 0:
        logger.warning("No JXL files found")
        # An empty run still owes the wrapper a summary: without one the
        # manifest recap prints "(no summary - ok)" in red, whose documented
        # meaning is "the child crashed, was killed, or never launched" — an
        # empty or mistyped Source folder was reported as a crash.
        emit_summary_json(
            args.summary_json, ok=0, overwritten=0, skipped=0, errors=0,
            log_file=log_file, dry_run=args.dry_run,
        )
        if _common._links_wait(_G) and not args.dry_run:
            sys.exit(1)
        return

    # Group JXLs into multi-page TIFF sets. Modes 6/7 (no explicit subfolder)
    # leave out the derivatives (jxlphoto-derived) while doing it.
    global _SKIP_DERIVED_INPUTS
    _SKIP_DERIVED_INPUTS = (not single_file and (
        args.mode == 6 or (args.mode == 7 and not EXPORT_JXL_SUBFOLDER)))
    mp_groups = collect_multipage_groups(jxls)

    # Groups this run refused to merge (more members than the split recorded,
    # and nothing to tell them apart). The files are still decoded — one TIFF
    # each — but the run must not report success: a folder in that state needs
    # a human, and a scheduled job reading the exit code has to hear about it.
    group_conflicts = list(_group_conflicts)

    # Build tasks: each task represents one output TIFF
    tasks = []
    for main_jxl, entries in mp_groups.items():
        # Filter thumbnail pages if requested. The ignored entries travel in
        # "ignored_thumbs" so the mode-8 delete block can KEEP them explicitly
        # (their pixels are not in the output TIFF, so deleting them would
        # destroy data the user never got back) and report them at delete time.
        ignored_thumbs = []
        group_size = len(entries)
        if THUMBNAIL_HANDLING == "ignore":
            ignored_thumbs = [e for e in entries if e[2]]
            entries = [e for e in entries if not e[2]]
            if not entries:
                logger.warning(f"SKIP group with only thumbnails | {main_jxl.name}")
                continue

        tiff = _planned_output(_group_naming_path(main_jxl, entries, group_size > 1), args)
        if tiff is None:
            continue
        _note_handled([(main_jxl, tiff)])           # round 126: the list's folder
        tasks.append({
            "type": "multi",
            "main_jxl": main_jxl,
            "entries": entries,
            "ignored_thumbs": ignored_thumbs,
            "final_tiff": tiff,
        })

    logger.info(f"TIFF outputs planned: {len(tasks)} (from {len(jxls)} JXLs, {len(mp_groups)} group(s))")
    # A second run in the SAME process (the test suite, or anything importing
    # this module) inherited the first run's `done` — every counter line of
    # the new run then started at [N+1/total]. Reset it wherever total is
    # (re)initialised. This lives here and not in _reset_abort: that helper is
    # the one every script shares (jxl_photo_common.py).
    _counter["done"] = 0
    _counter["total"] = len(tasks)
    # A-147: the delete counts are a run's, like the counter above.
    for _k in _delete_stats:
        _delete_stats[_k] = 0

    _abort_on_duplicate_outputs([(task["main_jxl"], task["final_tiff"]) for task in tasks])
    if not args.dry_run:
        _sweep_orphan_temps(task["final_tiff"] for task in tasks)

    # Cross-RUN output collision (bug #268). _abort_on_duplicate_outputs only
    # sees collisions inside THIS run; in the collapsing modes an output written
    # by an earlier run can belong to different sources entirely, and
    # overwriting it while deleting the new sources destroys the earlier photo.
    # None mode writes EXIF only, no XMP but the reduced-copy mark (#1112) — the
    # v1.6.0 minimal-output contract —
    # and the provenance marker lives in XMP, so copy_metadata (which writes it)
    # is skipped entirely. Honouring the contract is right; being quiet about
    # the consequence is not.
    # _run_collapses_structure, not a hand-written `mode == 0 and output`: mode 0
    # writing back into the source folder collapses nothing, and the ad-hoc test
    # warned there anyway.
    #
    # Runs BEFORE the dry-run block so a simulation PREVIEWS the refusals (the
    # encoder already does this) instead of promising outputs the real run will
    # refuse to write.
    if FORCE_NONE_MODE and (DELETE_SOURCE or _run_collapses_structure(
            args.mode, args.output,
            args.input.parent if args.input.is_file() else args.input)):
        logger.warning(
            "--none writes NO provenance marker (it keeps the minimal-metadata "
            "contract, and the marker is XMP), only a mark that the TIFF is a reduced "
            "copy: no record that proves which JXLs made them. In modes 2/4/5/6/7 — and in mode 0 with an output "
            "folder — a later run with --delete-source "
            "will REFUSE every one of them, and this script has no way to adopt them "
            "after the fact — the encoder's --provenance adopt has no counterpart here. "
            "Drop --none for runs you intend to re-run with --delete-source, or keep "
            "using a mode that preserves folder structure (0/1/3/8) for them.")

    tasks, _other_photos = _refuse_another_photo(
        tasks, args.workers, strict=DELETE_SOURCE and _run_collapses_structure(
            args.mode, args.output, args.input.parent if args.input.is_file() else args.input))
    if _other_photos:
        _counter["done"] = 0
        _counter["total"] = len(tasks)

    provenance_failures = []
    _src_root = args.input.parent if args.input.is_file() else args.input
    # Two levels (same design as the encoder). Deletion armed in a collapsing
    # mode: EVERY existing output must prove it came from these JXLs. Every
    # other run: a TIFF this run is about to OVERWRITE (--overwrite, or the
    # smart sync's "JXL newer" direction) is refused when its marker names
    # DIFFERENT JXLs. That is #268's missing half: a plain sync with no
    # deletion overwrote the decode of a same-named JXL that an earlier run
    # had already deleted — the TIFF was that photo's only copy. A marker-less
    # TIFF keeps its old handling (the smart sync refuses it as an original
    # master; an explicit --overwrite replaces it).
    _strict_guard = DELETE_SOURCE and _run_collapses_structure(args.mode, args.output, _src_root)
    if _strict_guard:
        _existing = sorted({t["final_tiff"] for t in tasks
                            if _path_state(t["final_tiff"]) != _PATH_ABSENT})
    else:
        _existing = sorted({t["final_tiff"] for t in tasks
                            if _would_overwrite_group(t["entries"], t["final_tiff"])})
    if _existing:
        _existing_set = set(_existing)
        logger.info(f"Provenance: checking {len(_existing)} existing output(s) "
                    f"(--provenance {PROVENANCE_CHECK})...")
        _marks = _read_source_markers_batch(_existing)
        _blocked = []
        for _t in list(tasks):
            _out = _t["final_tiff"]
            if _out not in _existing_set:
                continue
            _info = _marks.get(str(_out)) or {"src": None, "srcsum": None}
            _srcs = [e[0] for e in _t["entries"]]
            if _provenance_ok(_info, _srcs, PROVENANCE_CHECK):
                continue
            if _info.get("unread"):
                # X-A: "cannot tell" is not "no marker" — a TIFF whose markers
                # were never read may be the decode of other JXLs (the only
                # copy, once an earlier run deleted them). Refuse it, unless
                # the guard is off (never with --delete-source, which exits 2).
                if not _strict_guard and not OVERWRITE_GUARD:
                    logger.warning(f"  OVERWRITE (overwrite guard off) | "
                                   f"{_t['final_tiff'].name}: its provenance markers "
                                   f"could not be read")
                    continue
                _blocked.append((_t, "its provenance markers could not be read (the "
                                     "exiftool batch failed or stalled, or its XMP could not be parsed) — re-run once "
                                     "exiftool reads the folder again"))
                continue
            _unmarked = not (_info.get("src") or _info.get("srcsum"))
            if _unmarked and not _strict_guard:
                continue    # no proof either way: the old handling applies
            if not _unmarked and not _strict_guard and not OVERWRITE_GUARD:
                logger.warning(f"  OVERWRITE (overwrite guard off) | "
                               f"{_t['final_tiff'].name}: its provenance marker "
                               f"names other JXLs (renamed/moved folder, or a "
                               f"different photo)")
                continue
            _why = ("no provenance marker (written by an older version)"
                    if _unmarked
                    else "it was made from a different source")
            _blocked.append((_t, _why))
        if _blocked:
            if args.dry_run:
                # Simulation: report the refusals, touch nothing.
                logger.warning(
                    f"Dry run: {len(_blocked)} group(s) would be REFUSED: their output "
                    f"already exists and did not come from them.")
                for _t, _why in _blocked[:10]:
                    logger.warning(f"  would REFUSE | {_t['main_jxl']}")
                    logger.warning(f"    -> {_t['final_tiff']} ({_why})")
                if len(_blocked) > 10:
                    logger.warning(f"  ... and {len(_blocked) - 10} more")
            else:
                if _strict_guard:
                    logger.error(
                        f"REFUSING {len(_blocked)} group(s): their output already exists and "
                        f"did not come from them. Converting would overwrite someone else's "
                        f"output, and --delete-source would then destroy what it held.")
                else:
                    logger.error(
                        f"REFUSING {len(_blocked)} group(s): their output already exists and "
                        f"is the decode of DIFFERENT JXLs. Converting would overwrite it — "
                        f"and if an earlier run deleted those JXLs, that TIFF is the only "
                        f"copy of the photo.")
                for _t, _why in _blocked[:10]:
                    logger.error(f"    {_t['main_jxl']}")
                    logger.error(f"      -> {_t['final_tiff']} ({_why})")
                if len(_blocked) > 10:
                    logger.error(f"    ... and {len(_blocked) - 10} more")
                logger.error(
                    "  These were NOT converted and NOTHING was deleted. Rename them, "
                    + ("pick a mode that keeps folder structure (0/1/3/8), or drop "
                       "--delete-source." if _strict_guard else
                       "or decode them into another folder.") +
                    ("" if PROVENANCE_CHECK == "content" else
                     " If you MOVED the sources, re-run with --provenance content."))
                if _strict_guard:
                    logger.error(f"  Details: {GUARD_DOC_URL}")
                else:
                    for _l in _guard_refusal_hint(False, [_w for _, _w in _blocked]):
                        logger.error(_l)
                _bad = {id(_t) for _t, _ in _blocked}
                tasks = [t for t in tasks if id(t) not in _bad]
                # total is re-initialised for the reduced task list; done must
                # restart with it (same in-process re-run rule as above).
                _counter["done"] = 0
                _counter["total"] = len(tasks)
            # A refusal is a FAILURE, not a quiet skip (see the encoder) —
            # in a dry run it is a PREDICTED failure, reported as such.
            provenance_failures = [
                (str(_t["main_jxl"]),
                 f"refused: output {_t['final_tiff']} already exists and {_w}")
                for _t, _w in _blocked]

    # Dry run
    if args.dry_run:
        for task in tasks:
            entries = task["entries"]
            detail = ", ".join(f"{j.name}(p{idx}{' thumb' if th else ''}{' gray' if gray else ''})" for j, idx, th, _, _, gray, _ in entries)
            logger.info(f" DRY | {task['main_jxl'].name} -> {task['final_tiff']} | {detail}")
        logger.info(f"Dry run: {len(tasks)} output(s) would be generated from {len(jxls)} JXL(s).")
        # Preview the master-TIFF refusal too: without it the simulation
        # promised an output the real run will refuse to write. _would_refuse
        # is kept outside the smart-only branch: the --delete-source preview
        # below must exclude these groups in every mode (the delete gate
        # admits only ok/overwrite, and a refusal is neither).
        _would_refuse = []
        _would_refuse_edited = []
        _would_refuse_sent = set()
        if OVERWRITE is not False:
            # Round 127 fix pass 6 (m2 of fix-check 5): a sent original is
            # never written over (convert_multipage_jxl_group).
            for task in tasks:
                _sw = _sent_original_words(task["final_tiff"])
                if _sw:
                    _would_refuse.append(task["final_tiff"])
                    _would_refuse_sent.add(os.path.normcase(str(task["final_tiff"])))
                    logger.warning(f"  would REFUSE | {task['final_tiff']} ({_sw})")
                    _note_kept(task["main_jxl"], NP_SAFETY,
                               f"refusing to overwrite {_sw}", output=task["final_tiff"])
        if OVERWRITE == "smart":
            _prov_refused = {_p for _p, _ in provenance_failures}
            for task in tasks:
                _ft = task["final_tiff"]
                if _path_state(_ft) == _PATH_ABSENT:
                    continue
                if str(task["main_jxl"]) in _prov_refused:
                    continue    # already previewed by the provenance check
                if os.path.normcase(str(_ft)) in _would_refuse_sent:
                    continue    # said above
                # Both mtime directions refuse a marker-less TIFF: up to date
                # or not, an original master is never overwritten and never
                # reported as a skip. The old `continue` before this check
                # (TIFF newer = up to date) hid the up-to-date masters from
                # this preview while the real run refused them. The marker
                # must name THESE JXLs, like the real run requires.
                if not _decode_output_is_ours(_ft, [e[0] for e in task["entries"]]):
                    _would_refuse.append(_ft)
                    # Round 126 fix pass (B1): on the dry run's list too.
                    _note_kept(task["main_jxl"], NP_SAFETY,
                               f"refusing to overwrite {_ft.name}: this TIFF is not a decode "
                               f"of these JXLs (an original master, or another JXL's decode)",
                               output=_ft)
                elif (_would_overwrite_group(task["entries"], _ft)
                        and _decoded_tiff_edited(_ft)):
                    # Ours, JXL newer — but retouched since the decode: the
                    # real run refuses to decode over the edit (D5).
                    _would_refuse_edited.append(_ft)
                    _note_kept(task["main_jxl"], NP_SAFETY,
                               f"refusing to overwrite {_ft.name}: this TIFF was edited "
                               f"since it was decoded (--overwrite replaces it)", output=_ft)
            if _would_refuse:
                logger.warning(f"Dry run: {len(_would_refuse)} existing TIFF(s) are not "
                               f"decodes of these JXLs (ORIGINAL masters with no "
                               f"jxlphoto-src marker, or another JXL's decode) and would "
                               f"be REFUSED, not overwritten:")
                for _ft in _would_refuse[:10]:
                    logger.warning(f"  would REFUSE | {_ft}")
            if _would_refuse_edited:
                logger.warning(f"Dry run: {len(_would_refuse_edited)} existing TIFF(s) "
                               f"were EDITED after this tool decoded them and would be "
                               f"REFUSED, not overwritten (--overwrite replaces them):")
                for _ft in _would_refuse_edited[:10]:
                    logger.warning(f"  would REFUSE | {_ft}")
            _would_refuse += _would_refuse_edited
        if DELETE_SOURCE:
            # Groups the provenance gate predicted as REFUSED are excluded: the
            # real run removes them from the plan and deletes nothing for them,
            # so counting them here promised deletions that never happen. Same
            # for the master-TIFF refusals previewed above, and for --matrix:
            # its delete gate keeps EVERY source (it decodes through PPM and
            # cannot prove alpha was not dropped), so promising deletions
            # contradicted the gate point by point.
            _refused_names = {_p for _p, _ in provenance_failures}
            _master_refused = {os.path.normcase(str(_ft)) for _ft in _would_refuse}
            if USE_MATRIX_MODE:
                logger.warning(
                    f"Dry run: --delete-source is ARMED, but --matrix decodes through "
                    f"PPM and cannot prove alpha reached the TIFF, so the real run "
                    f"would DELETE NO source JXL(s) — all "
                    f"{sum(len(t['entries']) for t in tasks)} would be KEPT.")
            else:
                _live = [t for t in tasks
                         if str(t["main_jxl"]) not in _refused_names
                         and os.path.normcase(str(t["final_tiff"])) not in _master_refused]
                # The degraded decodes the gate keeps (D2), previewed: --depth 8
                # is decided by the depth marker, known now; --basic only after
                # djxl has run, so the files whose real profile lives in XMP
                # are announced as "may be kept".
                _depth8, _basic = [], []
                if DJXL_OUTPUT_DEPTH == 8:
                    _depth8 = [t for t in _live
                               if any(e[6] is None or e[6] > 8 for e in t["entries"])]
                if FORCE_BASIC_MODE and not FORCE_NONE_MODE:
                    _d8 = {id(t) for t in _depth8}
                    _rest = [t for t in _live if id(t) not in _d8]
                    _xmp_icc = _xmp_icc_jxls_batch(
                        [e[0] for t in _rest for e in t["entries"]])
                    _basic = [t for t in _rest
                              if any(os.path.normcase(str(e[0])) in _xmp_icc
                                     for e in t["entries"])]
                _n_kept8 = sum(len(t["entries"]) for t in _depth8)
                _n_basic = sum(len(t["entries"]) for t in _basic)
                _n = sum(len(t["entries"]) for t in _live) - _n_kept8
                logger.warning(
                    f"Dry run: --delete-source is ARMED. Up to {_n} source JXL(s) would be "
                    f"DELETED, each only after its TIFF is written and passes the "
                    f"integrity check.")
                if _n_kept8:
                    logger.warning(
                        f"Dry run: {_n_kept8} source JXL(s) would be KEPT: --depth 8 "
                        f"from a deeper (or unrecorded) source is a degraded copy, "
                        f"not the master.")
                if _n_basic:
                    logger.warning(
                        f"Dry run: up to {_n_basic} of them may be KEPT instead: their "
                        f"real colour profile is recorded in XMP, and --basic keeps "
                        f"the JXL whenever djxl's profile differs from it.")

        # Preview --delete-skipped: a dry run returns before process_group, so
        # without this the one destructive option acting on files this run does
        # NOT write would have no preview at all. It mirrors the real gate
        # check by check — including the refusals and the marker
        # certification, so "kept" counts the JXLs actually preserved, not
        # one per group.
        if DELETE_SOURCE and DELETE_SKIPPED:
            _refused_names = {_p for _p, _ in provenance_failures}
            _master_refused = {os.path.normcase(str(_ft)) for _ft in _would_refuse}
            _would_delete, _would_keep = [], []
            for task in tasks:
                _n_src = len(task["entries"]) + len(task.get("ignored_thumbs", []))
                if not _would_skip_group(task["entries"], task["final_tiff"]):
                    # Not a skip. In smart sync that is either a reconvert
                    # (the --delete-source topline's business) or a REFUSED
                    # master: the real run reports a KEEP and deletes nothing,
                    # so preview that as a keep instead of letting the group
                    # vanish from the count.
                    if os.path.normcase(str(task["final_tiff"])) in _master_refused:
                        _would_keep.append((task["main_jxl"],
                                            ("existing TIFF was edited after the "
                                             "decode (would be REFUSED)"
                                             if task["final_tiff"] in _would_refuse_edited
                                             else "existing TIFF looks like an original "
                                                  "master (would be REFUSED)"), _n_src))
                    continue
                if str(task["main_jxl"]) in _refused_names:
                    _would_keep.append((task["main_jxl"],
                                        "provenance gate would refuse it", _n_src))
                    continue
                if os.path.normcase(str(task["final_tiff"])) in _master_refused:
                    _would_keep.append((task["main_jxl"],
                                        "existing TIFF looks like an original "
                                        "master (would be REFUSED)", _n_src))
                    continue
                if USE_MATRIX_MODE:
                    _would_keep.append((task["main_jxl"],
                                        "--matrix cannot prove alpha reached "
                                        "the TIFF", _n_src))
                    continue
                if any(os.path.normcase(str(e[0])) in _mpg_marker_failures
                       for e in task["entries"]):
                    _would_keep.append((task["main_jxl"],
                                        "multipage marker read failed this run "
                                        "(group cannot be proven complete)", _n_src))
                    continue
                if (os.path.normcase(str(task["main_jxl"])) in _incomplete_groups
                        and not ALLOW_INCOMPLETE_GROUPS):
                    _would_keep.append((task["main_jxl"], "incomplete multi-page group",
                                        _n_src))
                elif _verify_tiff_integrity(task["final_tiff"]):
                    _would_delete.append(task)
                else:
                    _would_keep.append((task["main_jxl"], "output failed the integrity check",
                                        _n_src))
            # The real gate certifies a SKIPPED source on the FILE: the
            # jxlphoto-src marker MATCHING these sources is what proves the
            # existing TIFF is their decode (round 43, D-2 — the preview uses
            # the same _provenance_ok predicate as the gate, so a refused
            # delete is never counted as "would delete" here either). Move
            # marker-less/mismatched groups to would-keep — an original master
            # must never be counted as "would DELETE" (item 3's rule, previewed).
            if _would_delete:
                _marks = _read_source_markers_batch([t["final_tiff"] for t in _would_delete])
                _proven = []
                for t in _would_delete:
                    _info = _marks.get(str(t["final_tiff"])) or {"src": None, "srcsum": None}
                    _srcs = [e[0] for e in t["entries"]]
                    if (_provenance_ok(_info, _srcs, PROVENANCE_CHECK)
                            and not _provenance_proves_archive(_info, _srcs,
                                                               PROVENANCE_CHECK)):
                        # The gate's srcsum check, previewed.
                        _would_keep.append((t["main_jxl"],
                                            "existing TIFF was decoded from an "
                                            "earlier version of this source",
                                            len(t["entries"])))
                    elif _provenance_ok(_info, _srcs, PROVENANCE_CHECK):
                        _edited = (_decoded_tiff_edited(t["final_tiff"], for_delete=True)
                                   or _skipped_tiff_reduced(t["final_tiff"], t["entries"]))
                        if _edited:
                            # The gate's D5 and A-003 checks, previewed.
                            _would_keep.append((t["main_jxl"],
                                                f"existing TIFF {_edited}",
                                                len(t["entries"])))
                        else:
                            _proven.append(t)
                    else:
                        _would_keep.append(
                            (t["main_jxl"],
                             "existing TIFF carries no jxlphoto-src marker MATCHING "
                             "this source (not this tool's decode — refused)",
                             len(t["entries"])))
                _would_delete = _proven
            if _would_delete or _would_keep:
                _n_files = sum(len(t["entries"]) for t in _would_delete)
                _n_keep = sum(n for _, _, n in _would_keep)
                logger.warning(
                    f"Dry run: --delete-skipped would DELETE {_n_files} already-archived "
                    f"source JXL(s) from {len(_would_delete)} group(s), and keep "
                    f"{_n_keep}.")
                for _t in _would_delete[:10]:
                    for _j, *_ in _t["entries"]:
                        logger.warning(f"  would DELETE | {_j}")
                if len(_would_delete) > 10:
                    logger.warning(f"  ... and {len(_would_delete) - 10} more group(s)")
                for _j, _why, _n in _would_keep[:10]:
                    logger.info(f"  would KEEP {_n} source(s) ({_why}) | {_j}")
        # Predict the skips the real run makes: an existing output means
        # "SKIP (exists)" (or "SKIP (sync)" in smart mode). _would_skip_group
        # is the same predicate the real convert_multipage_jxl_group uses,
        # TOCTOU fallback and marker rule included. Groups the provenance gate
        # predicts as REFUSED are already excluded from ok via
        # provenance_failures; they must not also land in the skip count.
        _refused_names = {_p for _p, _ in provenance_failures}
        _planned = [_t for _t in tasks if str(_t["main_jxl"]) not in _refused_names]
        _to_write = [_t for _t in _planned
                     if not _would_skip_group(_t["entries"], _t["final_tiff"])]
        _sync_skips = len(_planned) - len(_to_write)
        if _sync_skips:
            logger.info(f"Dry run: {_sync_skips} output(s) already exist — "
                        f"{'smart sync would SKIP them' if OVERWRITE == 'smart' else 'they would be SKIPPED'}.")
        _master_refused = {os.path.normcase(str(_ft)) for _ft in _would_refuse}
        # So is a TIFF without marks in a --overwrite run that deletes
        # (convert_multipage_jxl_group, decision #6). A refused group is not
        # "ok", as in the real run: a program that counts what is left to do
        # by the dry run would find these for ever.
        _n_planned = len(_to_write)
        _to_write = [
            _t for _t in _to_write
            if os.path.normcase(str(_t["final_tiff"])) not in _master_refused
            and not (DELETE_SOURCE and OVERWRITE is True
                     and _path_state(_t["final_tiff"]) == _PATH_PRESENT
                     and not _decode_output_is_ours(_t["final_tiff"]))]
        _n_refused = _n_planned - len(_to_write)
        if _n_refused:
            logger.warning(f"Dry run: {_n_refused} output(s) would be REFUSED, the TIFF that "
                           f"is there kept; {len(_to_write)} would be written.")
        _replaced = _dry_run_replaced(_t["final_tiff"] for _t in _to_write)
        emit_summary_json(
            args.summary_json,
            # Up-to-date / existing outputs are SKIPs, not conversions: ok must
            # exclude them and skipped must include them, exactly like the real
            # run (which counts them at "skipped" and reports ok separately).
            # Without this the dry-run topline reported ok=1, skipped=0 for a
            # folder the real run reports ok=0, skipped=1 — and the wrapper
            # sums these toplines across every manifest entry (#409's encoder
            # twin, ported here). A group the provenance gate predicts as
            # REFUSED is already subtracted via provenance_failures and must
            # not also be counted as a skip.
            ok=max(0, len(tasks) - len(provenance_failures) - _sync_skips - _n_refused),
            overwritten=_replaced, skipped=_sync_skips,
            # A refused merge is a real prediction: those groups will not be
            # rebuilt. Reporting errors:0 next to a non-empty failure list made
            # the wrapper's recap contradict itself (same rule as the encoder).
            # The EXIT CODE is untouched — a simulation still returns 0.
            errors=len(group_conflicts) + len(provenance_failures),
            failures=provenance_failures + [(p, f"refused to merge the multi-page group: {r}")
                      for p, r in group_conflicts],
            extras={_REFUSED_MASTERS: _n_refused, _common.SUMMARY_OTHER_PHOTO: _other_photos,
                    **_common._skip_extras(_SKIPS)},
            log_file=log_file, dry_run=True,
        )
        return

    # Delete confirmation (after dry-run so simulations never prompt). Charged
    # for EVERY mode: deletion is a separate opt-in from the output layout, so a
    # direct `--mode 3 --delete-source` must ask exactly like mode 8 does — but
    # only when the plan can actually delete something (#432): an all-skip plan
    # (a no-TTY re-run over an already-archived folder) deletes nothing, and
    # asking for a token that ends in exit 3 would do so forever.
    if DELETE_SOURCE:
        logger.info(f"DELETE_SOURCE=True (mode {args.mode}): source JXLs will be deleted "
                    f"after their TIFF is written and verified")
        # DELETE_CONFIRM is tested BEFORE the probe: the wrapper always passes
        # --delete-confirm-off, and _plan_touches_sources spawns one exiftool
        # read per group to predict the skip classification — charging that
        # cost on every unattended run just to discard the answer.
        if DELETE_CONFIRM and _plan_touches_sources(tasks):
            if not confirm_deletion_jxl():
                logger.info("Deletion not confirmed -- exiting.")
                sys.exit(3)

    if args.mode == 2 and not args.input.is_file():
        output_root.mkdir(parents=True, exist_ok=True)

    # Group by output folder
    groups = {}
    for task in tasks:
        groups.setdefault(task["final_tiff"].parent, []).append(task)

    logger.info(f"Output groups: {len(groups)}")

    # Process
    ok = skipped = overwritten = aborted = 0
    # Groups whose existing TIFF is an original master (see "refused" in
    # convert_multipage_jxl_group). Counted apart: not a skip (nothing is up
    # to date — the JXL is newer) and not an error (refusing is the safe,
    # intended outcome, and a folder where the encoder left TIFF + JXL side
    # by side would otherwise fail every scheduled sync).
    refused = []
    err = len(provenance_failures) + len(group_conflicts)
    _reset_abort()  # a fresh run must not inherit a previous one's latch
    _source_identity.clear()
    # Which files actually failed, for the wrapper's end-of-run FAILURES list.
    # Counts alone don't answer "did something break in the middle?" — the user
    # walks away from a multi-hour manifest and needs the paths on return.
    failed_files = list(provenance_failures) + [
        (p, f"refused to merge the multi-page group: {r}") for p, r in group_conflicts]

    # ONE pool for the whole run. Feeding it folder by folder meant a folder
    # with fewer files than --workers could never fill the pool, and every
    # folder boundary drained it — modes 3/5/6/7 create one output folder per
    # shoot, so a big library ran at a fraction of the requested concurrency.
    # The staging move is still per-folder and still in bulk; it now fires when
    # that folder's last task lands (see process_group).
    with _ctrl_c_finishes_the_run():        # #702
        results = process_group(tasks, args.workers,
                                target_icc=args.target_icc)

    for result in results:
        status = result[1]
        if status == "ok":
            ok += 1
        elif status == "overwrite":
            ok += 1
            overwritten += 1
        elif status == "skipped":
            skipped += 1
        # Counted apart from BOTH skipped and errors: the run gave up
        # before these were tried, so they are neither a policy decision
        # nor a failure.
        elif status == "aborted":
            aborted += 1
        elif status == "refused":
            refused.append(str(result[2]) if len(result) > 2 else str(result[0]))
        elif status == "error":
            err += 1
            # result[0] is the source JXL path; result[2] is the reason.
            failed_files.append((str(result[0]),
                                 str(result[2]) if len(result) > 2 else "unknown error"))
        else:
            # A status no branch above counts (a new one, forgotten here) is an
            # error, never silence (refactor plan 261113, A4).
            err += 1
            failed_files.append((str(result[0]), f"internal: status {status!r} is not counted"))

    logger.info("\n" + "-"*50)
    if args.sync:
        logger.info(f"SYNC done: {ok - overwritten} new | {overwritten} reconverted | "
                    f"{skipped} up to date | {err} errors")
    else:
        logger.info(f"Done: {ok} OK | {overwritten} overwrites | {skipped} skipped | {err} errors")
    if _other_photos:
        logger.warning(f"Refused, the TIFF's name is another photo's: {_other_photos} JXL(s) "
                       f"(each one is listed; so at every run until one of the two is moved or "
                       f"renamed)")
    # P-37 (the owner's call, 2.31.1-dev12): the original TIFFs a run refused
    # are said in the summary — kept, and not an error of the run: the exit
    # code stays 0 for them (an original master where the output would go is
    # what the refusal protects, not a failure).
    _originals = _original_tiffs_among(refused)
    if _originals:
        logger.warning(f"Refused ({len(_originals)}): original TIFFs without this tool's "
                       f"marker — kept as they are, their JXLs not decoded; not counted as "
                       f"errors (exit code unchanged)")

    if _minor_metadata_failures and not EXIFTOOL_IGNORE_MINOR:
        _minor = sorted(_minor_metadata_failures)
        logger.warning(f"{len(_minor)} file(s) failed on a metadata error exiftool calls "
                       f"minor (maker notes it cannot parse, usually). Their JXLs are "
                       f"untouched:")
        for _p in _minor[:10]:
            logger.warning(f"  -> {_p}")
        if len(_minor) > 10:
            logger.warning(f"  -> ... and {len(_minor) - 10} more")
        logger.warning("  --exiftool-ignore-minor decodes them: exiftool then writes "
                       "anyway and carries the block it could not read over AS IT IS, "
                       "without checking it. That block (the camera's private maker "
                       "notes) may be unusable in the TIFF; the rest of the metadata is "
                       "copied as usual. Not available with --delete-source.")

    if refused:
        logger.warning(f"Refused: {len(refused)} existing TIFF(s) are not decodes of "
                       f"these JXLs — ORIGINAL masters (no jxlphoto-src marker), the "
                       f"decode of a DIFFERENT same-named JXL, or a decode EDITED "
                       f"since — and were NOT "
                       f"overwritten; their JXLs were not decoded and not deleted:")
        for _p in refused[:10]:
            logger.warning(f"  -> {_p}")
        if len(refused) > 10:
            logger.warning(f"  -> ... and {len(refused) - 10} more")
        logger.warning("  Decode them into another folder (e.g. --mode 1). For an "
                       "original master or an edited decode, --overwrite replaces "
                       "it if that is really intended; another JXL's decode is "
                       "never overwritten (see each KEEP line above).")

    # Loudest line in the block: on a batch that ran for hours the reason it
    # stopped must not be buried above the per-file scrollback.
    if _aborted():
        logger.error(f"RUN ABORTED: {_aborted()}")
        logger.error(f"  {aborted} file(s) were never attempted (not failures).")
    if DELETE_SOURCE:
        logger.info(f"Sources DELETED: {_delete_stats['deleted']}"
                    + (f" ({_delete_stats['deleted_archived']} already archived)"
                       if _delete_stats["deleted_archived"] else "")
                    + f" | kept by a gate: {_delete_stats['kept']}")

    logger.info(f"Log: {log_file}")

    # Emitted BEFORE the exit below: a run with failures is exactly the run the
    # wrapper most needs the summary from.
    emit_summary_json(
        args.summary_json,
        ok=ok, overwritten=overwritten, skipped=skipped, errors=err,
        log_file=log_file, failures=failed_files,
        extras={"Not attempted (run aborted)": aborted,
                _REFUSED_MASTERS: len(refused),
                _common.SUMMARY_OTHER_PHOTO: _other_photos,
                **_common._skip_extras(_SKIPS),
                _common.SUMMARY_DELETED: _delete_stats["deleted"],
                _common.SUMMARY_DELETED_ARCHIVED: _delete_stats["deleted_archived"],
                _common.SUMMARY_KEPT: _delete_stats["kept"]},
    )

    _report_staging_leftovers(TEMP2_DIR)

    # Exit 2 = aborted, and it outranks exit 1: a run that gave up early is not
    # the same event as a run that finished with some bad files, and automation
    # has to be able to tell them apart (the aborted one is worth retrying).
    # A Ctrl+C ends as the interrupt it was, after this summary (#702).
    _end_if_interrupted()
    if _aborted():
        sys.exit(2)

    # Non-zero exit when any file failed so wrappers/automation can detect it.
    if err > 0 or _other_photos or _common._links_wait(_G):
        sys.exit(1)

if __name__ == "__main__":
    _common._ctrl_c_stops_children(_G)      # C4
    if "--serve" in sys.argv[1:]:
        sys.exit(_common._serve(_G, main, sys.argv[1:]))
    try:
        main()
    except KeyboardInterrupt:       # after the summary of an interrupted run (#702)
        sys.exit(_common._interrupted_exit(_G))     # 130; a line if planning (A-150)

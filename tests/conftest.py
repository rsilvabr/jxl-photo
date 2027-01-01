#!/usr/bin/env python3
"""Suite-wide isolation for the child scripts' run-scoped globals.

The four child scripts mutate module-level globals from CLI flags (`if args.x:`
one-way assignments). Each script got its own reset at `main()` entry in round
43, but an in-process `main()` call in a test still leaves the process armed
until the next `main()`: `tests/test_audit_round37.py` followed by
`tests/test_audit_round40.py` produced two failures purely from a leaked
`dec.DELETE_SOURCE`. The transcoder's `_tool_version` lru_cache had the mirror
problem — a warmed cache turned the eager dry-run subprocess into a no-op, so
`tests/test_transcoder_fixes.py` only passed when another test had warmed it
first.

This fixture makes every test independent of execution order: it snapshots the
run-scoped globals around each test and restores them afterwards, and clears
the transcoder's tool-version cache before and after. It restores AFTER the
test (never resets before): a test that intentionally sets a global mid-test
must see it during the test.

The global lists come from each module's OWN mechanism — the decoder's
`_RUN_ASSIGNABLE`, the other three's `_RUN_DEFAULTS` keys — so the fixture
cannot drift from the modules. Run state that a `main()`/`cmd_*` resets with a
plain assignment at its top (the transcoder's and the recompressor's
resize/sharpen/derivative state) is read from the script's own source, for the
same reason: no list here to keep in step by hand.

Modules are looked up in `sys.modules` lazily, never imported here: test files
that point `JXL_ENCODER_UNDER_TEST` at an extracted copy must be the first to
import `jxl_tiff_encoder`, or the override would be silently ignored. A module
a test imports for the FIRST time has no pre-test state to restore; its
import-time values are captured instead (`_RUN_DEFAULTS` / the decoder's
pre-run record), so even that test cannot leak its flags.
"""

import ast
import functools
import logging
import os
import re
import shutil
import sys
import tempfile
import time
import types
from pathlib import Path

import _times
import pytest
from _kept_bytecode import keep

# ---------------------------------------------------------------------------
# Speed (2026-12-23). Nothing here changes what a test sees; each line stands
# for minutes of a whole run (measured with -n 14):
#
# 1. The scripts' bytecode. A script run as a program imports
#    jxl_photo_common, 18 000 lines that Python compiles again at EVERY start
#    when it may not keep the result -- and some shells set
#    PYTHONDONTWRITEBYTECODE=1: 1.2 s of processor per run, thousands of runs.
#    The main process of the suite writes it once, CHECKED BY CONTENT
#    (_kept_bytecode.py, which also takes it along where a test copies the
#    scripts or starts one through a few lines of its own).
# 2. The test files' own bytecode, kept while they are collected.
# 3. While they are collected, one answer per program asked with
#    shutil.which (519 searches of the PATH, 10 s, in each worker).
# 4. One syntax tree per source for the many tests that read the scripts as
#    text (ast.parse: a second each time). No test may change a tree it got
#    from ast.parse; one that must takes a copy (test_helper_parity.py).
# 5. The words of a node of such a tree: ast.get_source_segment splits the whole
#    source into its lines at every call (one test asked 20 000 times: 4 minutes).
# ---------------------------------------------------------------------------
_REPO = Path(__file__).resolve().parent.parent


if "PYTEST_XDIST_WORKER" not in os.environ:
    for _source in (*sorted(_REPO.glob("*.py")), *sorted((_REPO / "tools").glob("*.py"))):
        keep(_source)


_plain_ast_parse = ast.parse
_ast_of_source = functools.lru_cache(maxsize=16)(_plain_ast_parse)


def _ast_parse_once(source, *args, **kwargs):
    if args or kwargs or not isinstance(source, str) or len(source) < 50_000:
        return _plain_ast_parse(source, *args, **kwargs)
    return _ast_of_source(source)


ast.parse = _ast_parse_once

_plain_segment = ast.get_source_segment


@functools.lru_cache(maxsize=4)
def _lines_of(source):
    """As Python counts them: \r\n, \r and \n end a line, and nothing else does."""
    return re.findall(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+", source)


def _segment(source, node, *, padded=False):
    """ast.get_source_segment, with the lines split once for each source."""
    end, stop = getattr(node, "end_lineno", None), getattr(node, "end_col_offset", None)
    if padded or end is None or stop is None or len(source) < 50_000:
        return _plain_segment(source, node, padded=padded)
    lines, first = _lines_of(source), node.lineno - 1
    if end - 1 == first:
        return lines[first].encode()[node.col_offset:stop].decode()
    return "".join([lines[first].encode()[node.col_offset:].decode(), *lines[first + 1:end - 1],
                    lines[end - 1].encode()[:stop].decode()])


ast.get_source_segment = _segment


# The quick block (`--quick`): what tests/quick.txt names, made by `python tests/which.py
# --make-quick` from the times of the last whole run. (Given as `@tests/quick.txt`, pytest
# compares every line with every file: 50 s before the first test.)
def pytest_addoption(parser):
    parser.addoption("--quick", action="store_true", default=False,
                     help="only the tests of tests/quick.txt")


def _windows_close_at_once():
    """A window without a page ends by itself after some 12 s. The whole suite waits for that
    after each file of pages; the quick block ends it."""
    from gui.dev import drive

    def leave(self, *exc):
        self.edge.kill()
        self.app.kill()
        self.app.wait(25)
        time.sleep(0.3)
        shutil.rmtree(self.tmp, ignore_errors=True)

    drive.Session.__exit__ = leave


def _is_quick(test, wanted):
    """`wanted` holds files, functions and single cases."""
    return test in wanted or test.split("::")[0] in wanted or test.split("[")[0] in wanted


def _quick_list(config):
    if "_quick" not in config.__dict__:
        config._quick = set((Path(__file__).parent / "quick.txt").read_text(
            encoding="utf-8").splitlines())
        config._quick_files = {q.split("::")[0] for q in config._quick}
    return config._quick


def pytest_ignore_collect(collection_path, config):
    if config.getoption("--quick") and collection_path.suffix == ".py":
        _quick_list(config)
        return True if f"tests/{collection_path.name}" not in config._quick_files else None
    return None


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--quick"):
        return
    wanted, keep_, out = _quick_list(config), [], []
    for item in items:
        test = f"tests/{item.path.name}::{item.nodeid.partition('::')[2]}"
        (keep_ if _is_quick(test, wanted) else out).append(item)
    config.hook.pytest_deselected(items=out)
    items[:] = keep_


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_collection(session):
    which, no_bytecode = shutil.which, sys.dont_write_bytecode
    shutil.which = functools.lru_cache(maxsize=None)(which)
    sys.dont_write_bytecode = False
    try:
        yield
    finally:
        shutil.which, sys.dont_write_bytecode = which, no_bytecode

# Every log the suite produces — in-process main() runs and scripts run as
# subprocesses — goes to a throwaway folder instead of Logs\ next to the
# scripts (that folder had grown to ~25 700 files, synced by OneDrive).
_TEST_LOG_DIR = tempfile.mkdtemp(prefix="jxlphoto_test_logs_")
os.environ["JXLPHOTO_LOG_DIR"] = _TEST_LOG_DIR
# No script settings overlay: a real one on this PC (next to the scripts or
# in the home folder) must never change what the suite runs. Empty = off;
# the overlay tests set their own file.
os.environ["JXLPHOTO_SETTINGS"] = ""
os.environ.pop("JXLPHOTO_ASIDE_RECEIPTS", None)     # a window's own copies of its journals
# Nor the programs chosen on this PC (round 131): the suite runs the PATH's.
# Empty = no choice; the tests of the choice name their own file.
os.environ["JXLPHOTO_PROGRAMS"] = ""
# Nor the presets of this PC: without a chosen folder the window would take up
# those in the home folder, and a routine made in it would be written there.
os.environ["JXLGUI_PRESETS"] = "beside"
# The window looks for a disk whose letter has changed (gui/jxl_places.py: letters). In a test it asks
# only these: two that stand in for a disk, and the one of the scratch folder. Never a real drive of photos.
os.environ["JXLGUI_LETTERS"] = "BEQ"
# No "new release" check: a test never asks GitHub.
os.environ["JXLPHOTO_NO_UPDATE_CHECK"] = "1"
# The encoder's cautious ICC cache lives in %APPDATA%\jxl-photo\icc-cache: the
# suite's lossy encodes of its test profiles wrote their verdicts into this
# PC's real cache (the rc7 review). A throwaway APPDATA instead — the toolkit
# reads APPDATA for that cache only. Python's user site is pinned where it is
# (PYTHONUSERBASE), so a subprocess finds the same packages.
import site as _site  # noqa: E402
os.environ.setdefault("PYTHONUSERBASE", _site.getuserbase())
_TEST_APPDATA = tempfile.mkdtemp(prefix="jxlphoto_test_appdata_")
os.environ["APPDATA"] = _TEST_APPDATA
# `jxl_photo.py setup` reads and writes PATH values: under the suite, a JSON
# copy (JXLPHOTO_SETUP_PATH_STORE), never the registry, and its backups go to
# a throwaway LOCALAPPDATA (test_setup_tools.py asserts both).
_TEST_SETUP_DIR = tempfile.mkdtemp(prefix="jxlphoto_test_setup_")
os.environ["JXLPHOTO_SETUP_PATH_STORE"] = os.path.join(_TEST_SETUP_DIR, "path_store.json")
_TEST_LOCALAPPDATA = tempfile.mkdtemp(prefix="jxlphoto_test_localappdata_")
os.environ["LOCALAPPDATA"] = _TEST_LOCALAPPDATA
# Windows' Python install manager (the `py` and `python` of WindowsApps) keeps
# its runtimes under %LOCALAPPDATA%\Python: started with the throwaway one it
# finds none, downloads one there and registers it in HKCU\Software\Python in
# place of this PC's (found 2026-12-22, from `setup --check`'s question to
# `py`). No test needs it: its folder leaves the PATH, and should a test reach
# it by its full path, it may not install.
os.environ["PATH"] = os.pathsep.join(
    p for p in os.environ.get("PATH", "").split(os.pathsep)
    if os.path.basename(p.strip('"').rstrip("\\/")).lower() != "windowsapps")
os.environ["PYTHON_MANAGER_AUTOMATIC_INSTALL"] = "false"
# And should a test drop that variable (or build a _PathStore), its write still
# never reaches the registry: every winreg writer refuses under the suite.
if os.name == "nt":
    import winreg as _winreg

    def _registry_write_refused(name):
        def refuse(*a, **k):
            raise PermissionError(f"winreg.{name} refused under the test suite "
                                  f"(tests/conftest.py): no test writes the registry")
        return refuse

    for _name in ("SetValue", "SetValueEx", "DeleteValue", "DeleteKey", "DeleteKeyEx"):
        if hasattr(_winreg, _name):
            setattr(_winreg, _name, _registry_write_refused(_name))

# A wide console for rich: it wraps at the terminal width, so a phrase the
# tests look for could be split by the wrap — and under pytest-xdist
# (`-n 8`, the suite's normal command) the tmp paths are longer and the
# worker has no real terminal. Set before any test module imports the
# wrapper, which builds its Console at import time.
os.environ.setdefault("COLUMNS", "240")

# The menu's Explorer-thumbnail tip depends on this PC's registry: off, so a
# test that scripts the menu or the settings screen sees the same prompts on
# every machine. tests/test_thumbnail_tip.py turns it back on per test.
os.environ["JXLPHOTO_THUMBNAIL_TIP"] = ""

# EXPLORER_THUMBNAIL = "auto" covers lossy outputs too when jxl-thumb is
# installed for the user running the tests: pinned to "not installed" so the
# encodes are the same on every machine (test_explorer_thumbnail.py sets 1
# where it means to).
os.environ["JXLPHOTO_JXL_THUMB"] = "0"


def _registered_pythons():
    """{version: its folder} of the Pythons registered for this user (read
    only; {} elsewhere than on Windows)."""
    found = {}
    if os.name != "nt":
        return found
    try:
        with _winreg.OpenKey(_winreg.HKEY_CURRENT_USER, r"Software\Python\PythonCore") as core:
            for i in range(_winreg.QueryInfoKey(core)[0]):
                tag = _winreg.EnumKey(core, i)
                try:
                    found[tag] = _winreg.QueryValue(core, tag + r"\InstallPath")
                except OSError:
                    found[tag] = None
    except OSError:
        pass
    return found


def pytest_sessionstart(session):
    session.config._pythons_before = _registered_pythons()


def pytest_sessionfinish(session, exitstatus):
    # The guard behind the two lines above: a run that changed the Pythons
    # registered on this PC fails (asked once, by the main process).
    if not hasattr(session.config, "workerinput"):
        _before = getattr(session.config, "_pythons_before", None)
        _after = _registered_pythons()
        if _before is not None and _after != _before:
            print(f"\nERROR: the Pythons registered in HKCU\\Software\\Python changed during "
                  f"this run (a test reached the Python install manager?)\n  before: {_before}"
                  f"\n  after:  {_after}", file=sys.stderr)
            session.exitstatus = pytest.ExitCode.TESTS_FAILED
    # The scripts' FileHandlers keep their last log open, and Windows cannot
    # delete an open file: close them first or the folder is left behind.
    logging.shutdown()
    shutil.rmtree(_TEST_LOG_DIR, ignore_errors=True)
    shutil.rmtree(_TEST_APPDATA, ignore_errors=True)
    shutil.rmtree(_TEST_SETUP_DIR, ignore_errors=True)
    shutil.rmtree(_TEST_LOCALAPPDATA, ignore_errors=True)


@functools.lru_cache(maxsize=None)
def _reset_at_entry(path: str) -> tuple:
    """The globals a main()/cmd_* of this script assigns with a plain statement
    at its top level: run state reset at every entry, outside _RUN_DEFAULTS
    (the recompressor's and the transcoder's resize/sharpen/derivative state).
    Without them restored between tests, a test that ran main() with
    --resize-long or --output-icc in-process left DERIVATIVE on, and a later
    convert_one() test in the same worker took the derivative route
    (test_uptodate_prefilter.py or test_subprocess_capture.py before
    test_recompressor.py::TestConvertOne: 6 failures, already on v2.28.0).
    Read from the source so a new one needs no list here."""
    try:
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
    except (OSError, SyntaxError, ValueError):
        return ()
    names = []
    for fn in tree.body:
        if not (isinstance(fn, ast.FunctionDef)
                and (fn.name in ("main", "_configure_run") or fn.name.startswith("cmd_"))):
            continue
        declared = {n for node in ast.walk(fn) if isinstance(node, ast.Global)
                    for n in node.names}
        for stmt in fn.body:
            if isinstance(stmt, ast.Assign):
                for target in stmt.targets:
                    names += [n.id for n in ast.walk(target)
                              if isinstance(n, ast.Name) and n.id in declared]
    return tuple(dict.fromkeys(names))

_CHILD_MODULES = (
    "jxl_tiff_encoder",
    "jxl_tiff_decoder",
    "jxl_jpeg_transcoder",
    "jxl_recompressor",
)


# What the wizard's menu S changes in a script it has loaded
# (_refresh_child_overlays, rc6 #716): every overlay setting, plus these, and
# the CONTENT of _RUN_DEFAULTS. A menu-S test left rec.ON_DOWNGRADE = "skip"
# for the next test of its worker (the review of rc6, S2).
_OVERLAY_STATE = ("_SETTINGS_OVERLAY", "_DECODER_OUTPUT_FOLDERS",
                  "_other_tool_folders_cache")


def _run_global_names(mod) -> tuple:
    names = []
    defaults = getattr(mod, "_RUN_DEFAULTS", None)
    if isinstance(defaults, dict):
        names.extend(defaults)
    assignable = getattr(mod, "_RUN_ASSIGNABLE", None)
    if assignable:
        names.extend(assignable)
    source = getattr(mod, "__file__", None)
    if source:
        names.extend(_reset_at_entry(source))
    names.extend(getattr(mod, "_OVERLAY_SETTINGS", None) or ())
    names.extend(_OVERLAY_STATE)
    return tuple(dict.fromkeys(names))


def _snapshot(mod) -> dict:
    values = {name: getattr(mod, name)
              for name in _run_global_names(mod) if hasattr(mod, name)}
    defaults = getattr(mod, "_RUN_DEFAULTS", None)
    if isinstance(defaults, dict):
        values[_RUN_DEFAULTS_CONTENT] = dict(defaults)
    return values


# A key no global has: the _RUN_DEFAULTS dict's content in a snapshot.
_RUN_DEFAULTS_CONTENT = "<_RUN_DEFAULTS content>"


def _clear_tool_version_cache():
    """`_tool_version` lives in jxl_photo_common (each script binds it by
    name) and caches per process: every script's History entry and version
    gates read it, so no test inherits another test's answer, whichever
    scripts it imported. A test's double in its place (a plain function) has
    no cache to clear."""
    for name in ("jxl_photo_common", "jxl_jpeg_transcoder"):
        fn = getattr(sys.modules.get(name), "_tool_version", None)
        clear = getattr(fn, "cache_clear", None)
        if clear is not None:
            clear()


@pytest.fixture(autouse=True)
def _isolate_run_globals():
    _clear_tool_version_cache()
    transcoder = sys.modules.get("jxl_jpeg_transcoder")
    if transcoder is not None and hasattr(transcoder, "_planned_outputs"):
        transcoder._planned_outputs.clear()
    # "Can exiftool run several commands in one process?" is asked once per
    # run (_exiftool_batch_ok) and kept: a test asks again under its own
    # doubles, never inheriting another test's answer (refactor F6). The
    # prefetched reads are per thread and per file; none survives a test.
    for name in _CHILD_MODULES:
        mod = sys.modules.get(name)
        if mod is not None and isinstance(getattr(mod, "_EXIFTOOL_BATCH", None), dict):
            mod._EXIFTOOL_BATCH.clear()
        if mod is not None and hasattr(mod, "_EXIFTOOL_PREFETCH"):
            mod._EXIFTOOL_PREFETCH.results = {}
        # How a proven source goes is chosen by main() at the start of every
        # run; the many tests that call a delete gate by itself are about a
        # run that deletes, whatever test ran before them.
        if mod is not None and hasattr(mod, "_LET_GO"):
            mod._LET_GO["how"] = "delete"
            mod._ASIDE.clear()
        # Nor is it a run in modes 6 and 7, whose links another test left: its lock
        # keeps every source that does not lie in that test's folder.
        if mod is not None and hasattr(mod, "_LINKS"):
            mod._LINKS = None

    saved = {name: _snapshot(sys.modules[name])
             for name in _CHILD_MODULES if name in sys.modules}
    try:
        yield
    finally:
        for name in _CHILD_MODULES:
            mod = sys.modules.get(name)
            if mod is None:
                continue
            if name in saved:
                values = dict(saved[name])
            else:
                # First imported DURING this test: restore its import-time
                # settings (its own _RUN_DEFAULTS where it has one) — and, over
                # them, the script's own values from before any overlay: a
                # menu-S test imports the script it edits and
                # _refresh_child_overlays then sets the file's values in it,
                # its _RUN_DEFAULTS too (the review of rc6, S2).
                values = dict(getattr(mod, "_RUN_DEFAULTS", None) or {})
                script = (getattr(mod, "_SETTINGS_OVERLAY", None) or {}).get("script")
                if isinstance(script, dict):
                    values.update(script)
                    rd = getattr(mod, "_RUN_DEFAULTS", None)
                    if isinstance(rd, dict):
                        values[_RUN_DEFAULTS_CONTENT] = {
                            k: script.get(k, v) for k, v in rd.items()}
                # What the script built from those settings at its import
                # (rc6's second review, N4): made again from the suite's own
                # environment (the test's overlay variable is gone by now).
                if hasattr(mod, "_other_tool_folders_cache"):
                    values["_other_tool_folders_cache"] = None
                if callable(getattr(mod, "_decoder_output_folders", None)):
                    try:
                        values["_DECODER_OUTPUT_FOLDERS"] = mod._decoder_output_folders()
                    except Exception:
                        pass
            content = values.pop(_RUN_DEFAULTS_CONTENT, None)
            if content is not None and isinstance(getattr(mod, "_RUN_DEFAULTS", None), dict):
                mod._RUN_DEFAULTS.clear()
                mod._RUN_DEFAULTS.update(content)
            for gname, value in values.items():
                setattr(mod, gname, value)
            # The abort latch and the Ctrl+C state (#702): a test that ended in
            # an interrupt left them set, and later delete-gate tests in the
            # same worker kept every source (the second review of rc5, S1).
            if hasattr(mod, "_abort_reason"):
                mod._abort_reason = None
            for gname, value in (("_ctrl_c_seen", False), ("_ctrl_c_armed", True)):
                if hasattr(mod, gname):
                    setattr(mod, gname, value)
            # A-092 (2.31.1-dev11): a press that stopped at once latches
            # _STOP_TOOLS; no tool of a later test may be refused for it.
            if isinstance(getattr(mod, "_STOP_TOOLS", None), set):
                mod._STOP_TOOLS.clear()
        # The decoder restores its globals at the next main() entry from a delta
        # record; a stale record would replay over the values restored above.
        decoder = sys.modules.get("jxl_tiff_decoder")
        prev = getattr(decoder, "_prev_run_globals", None) if decoder is not None else None
        if isinstance(prev, dict):
            if "jxl_tiff_decoder" not in saved:
                # First imported during this test: the record holds the values
                # it had BEFORE that test's runs — exactly what to restore.
                for gname, value in prev.items():
                    setattr(decoder, gname, value)
            prev.clear()
        _clear_tool_version_cache()


@pytest.fixture(autouse=True)
def _no_worker_memory_cap():
    """The worker memory cap reads the REAL machine's free memory; existing
    tests must not depend on it. Tests of the cap set the fraction back.

    Restores by hand instead of using the `monkeypatch` fixture: depending on
    `monkeypatch` forces it to be set up as part of this autouse fixture, which
    moved its UNDO after the module-level `_clear_version_cache` teardown in
    tests/test_version_gating.py and made that teardown call cache_clear() on a
    monkeypatched plain function. Snapshot/restore keeps the original fixture
    ordering.
    """
    saved = []
    for name in ("jxl_tiff_encoder", "jxl_recompressor"):
        mod = sys.modules.get(name)
        if mod is not None and hasattr(mod, "WORKER_MEMORY_FRACTION"):
            saved.append((mod, mod.WORKER_MEMORY_FRACTION))
            mod.WORKER_MEMORY_FRACTION = 0
    try:
        yield
    finally:
        for mod, value in saved:
            mod.WORKER_MEMORY_FRACTION = value


@pytest.fixture
def tagbox_unchecked(monkeypatch):
    """Round 123 (the checker's M-2): every gate that decodes, replaces,
    recompresses or deletes a JXL reads its marks to hold its tag box against
    its jxlphoto-tagbox mark. A test whose JXLs are stubs (bytes ExifTool
    cannot read) is not about the tag box: with this fixture the mark is
    taken as agreeing with the box. codesum_unchecked asks for it (the same
    stubs). The box and its mark are pinned by
    tests/test_crossfix_r123_tag_box.py and test_crossfix_r123_tag_box_mark.py
    with real files."""
    import importlib
    for name in ("jxl_tiff_encoder", "jxl_tiff_decoder", "jxl_recompressor",
                 "jxl_jpeg_transcoder"):
        mod = importlib.import_module(name)
        for fn in ("_tagbox_mark_problem", "_tagbox_why"):
            if hasattr(mod, fn):
                monkeypatch.setattr(mod, fn, lambda *a, **k: None)
    yield


@pytest.fixture
def metadata_unchecked(monkeypatch):
    """Round 124 (D-5): every output is read back and compared with its
    source (_metadata_check), and a difference no rule of its route declares
    or reports is the file's error. A test whose files are stubs (bytes that
    are no JXL, a fake codec's output, a metadata copy replaced by a no-op)
    is not about that comparison: with this fixture the check finds nothing
    and an existing output is judged clean. The check itself is pinned by
    tests/test_crossfix_r117_metadata_verifier.py and
    tests/test_crossfix_r124_metadata_enforced.py with real files."""
    import importlib
    for name in ("jxl_tiff_encoder", "jxl_tiff_decoder", "jxl_recompressor",
                 "jxl_jpeg_transcoder"):
        mod = importlib.import_module(name)
        monkeypatch.setattr(mod, "_metadata_check", lambda *a, **k: [])
        monkeypatch.setattr(mod, "_metadata_judge", lambda *a, **k: None)
    # B-1 of round 124's check: the decoder's --delete-skipped finds the page
    # of an existing TIFF that holds each JXL before it judges it; a stub
    # TIFF has none to count: the JXLs in order, page 0 first.
    dec = importlib.import_module("jxl_tiff_decoder")
    monkeypatch.setattr(dec, "_existing_tiff_pages",
                        lambda entries, path: [(e[0], i) for i, e in enumerate(
                            sorted(entries, key=lambda e: (e[1], bool(e[2]))))])
    yield


@pytest.fixture
def codesum_unchecked(monkeypatch, tagbox_unchecked):
    """Round 115 (U-04): every script checks a JXL's integrity record
    (jxlphoto-codesum) before it decodes, replaces or trusts it, and every
    writer reads its own record back. A test whose JXLs are stubs (bytes that
    are no codestream, a fake codec's output, a fake exiftool answer) is not
    about that record: with this fixture the check finds nothing to refuse,
    a writer's own record is taken as written, and its token is a fixed
    value. The record itself is pinned by tests/test_crossfix_r115_codesum.py
    with real files."""
    import importlib
    common = importlib.import_module("jxl_photo_common")
    fixed = common.CODESUM_PREFIX + "0" * 32
    for name in ("jxl_tiff_encoder", "jxl_tiff_decoder", "jxl_recompressor",
                 "jxl_jpeg_transcoder"):
        mod = importlib.import_module(name)
        monkeypatch.setattr(mod, "_codesum_refusal", lambda *a, **k: None)
        monkeypatch.setattr(mod, "_codesum_problem", lambda *a, **k: ("ok", ""))
        if hasattr(mod, "_own_codesum_problem"):       # the writers
            monkeypatch.setattr(mod, "_own_codesum_problem", lambda *a, **k: None)
        if hasattr(mod, "_codesum_token"):
            monkeypatch.setattr(mod, "_codesum_token", lambda *a, **k: fixed)
    yield


# ---------------------------------------------------------------------------
# The common module (jxl_photo_common.py): a test double must reach the code
# that moved there. A script binds a pure shared helper by name
# (`X = _common.X`) and shares the standard modules with it (`os`, `time`,
# `subprocess`), so `monkeypatch.setattr(enc, "X", fake)` alone replaces the
# SCRIPT's binding: a common function reading X directly would keep the real
# one, and the test would pass without testing what it did when that code
# lived in the script. So the double is MIRRORED into the common module for
# the test, whenever the common code the script uses (the functions it binds
# or shims, and what they call) reads that name directly and the script's
# binding was the common module's own object. The functions that read the
# script through `g.` need nothing: they see the script's binding.
# tests/test_common_module.py checks the mirror; the `mock.patch` forms,
# which this cannot see, are checked there statically.
# ---------------------------------------------------------------------------

_COMMON_READS = {}
_MISSING = object()


def _common_reads(common) -> dict:
    """{function of the common module: the globals it reads directly (not
    via g), its nested functions included}."""
    path = getattr(common, "__file__", None)
    if not path:
        return {}
    try:
        key = (path, os.path.getmtime(path))
    except OSError:
        return {}
    if key not in _COMMON_READS:
        import symtable
        with open(path, encoding="utf-8") as f:
            table = symtable.symtable(f.read(), path, "exec")
        reads = {}

        def walk(t, names):
            for s in t.get_symbols():
                if s.is_global() and s.is_referenced():
                    names.add(s.get_name())
            for c in t.get_children():
                walk(c, names)

        for child in table.get_children():
            names = set()
            walk(child, names)
            reads[child.get_name()] = frozenset(names)
        _COMMON_READS[key] = reads
    return _COMMON_READS[key]


def _names_read_for(target, common) -> set:
    """What the common code the script `target` uses reads directly: every
    common function the script binds or shims (an attribute of the same
    name), and every common function those call directly, transitively."""
    reads = _common_reads(common)
    stack = [fn for fn in reads if hasattr(target, fn)]
    seen, names = set(), set()
    while stack:
        fn = stack.pop()
        if fn in seen:
            continue
        seen.add(fn)
        names |= reads.get(fn, frozenset())
        stack.extend(n for n in reads.get(fn, ()) if n in reads)
    return names


def _mirror_target(target, name):
    """The common module to mirror `target.name` into, or None."""
    common = getattr(target, "_common", None)
    if not isinstance(common, types.ModuleType) or not isinstance(name, str):
        return None
    if getattr(target, name, _MISSING) is not getattr(common, name, _MISSING):
        return None
    return common if name in _names_read_for(target, common) else None


def _setattr_target(args, kwargs):
    """(object, name) a MonkeyPatch.setattr call replaces, or (None, None)."""
    target = name = None
    if args and isinstance(args[0], str) and "." in args[0]:
        modpath, _, name = args[0].rpartition(".")
        target = sys.modules.get(modpath)
    elif len(args) >= 2:
        target, name = args[0], args[1]
    elif args and "name" in kwargs:
        target, name = args[0], kwargs["name"]
    return target, name


# On the CLASS, not on the `monkeypatch` fixture: `pytest.MonkeyPatch.context()`
# and a hand-made `MonkeyPatch()` hand out objects the fixture never sees.
# tests/test_audit_round39_transcoder.py's positive control replaced
# `tr._tool_version` that way, and `_tool_at_least` (moved to the common
# module) kept asking the djxl installed on the machine: the test passed with
# djxl 0.12 and would have failed with an older one.
_plain_setattr = pytest.MonkeyPatch.setattr


def _mirroring_setattr(self, *args, **kwargs):
    target, name = _setattr_target(args, kwargs)
    common = _mirror_target(target, name) if target is not None else None
    result = _plain_setattr(self, *args, **kwargs)
    if common is not None:
        _plain_setattr(self, common, name, getattr(target, name))
    return result


if getattr(pytest.MonkeyPatch.setattr, "__name__", "") != "_mirroring_setattr":
    pytest.MonkeyPatch.setattr = _mirroring_setattr


# ---------------------------------------------------------------------------
# A script run as a program goes to a process that is ready (_script_host.py:
# what it does and what it cannot show). Only the calls of the TEST FILES, and
# only `subprocess.run([sys.executable, <script>, ...])` with its output
# captured: a Popen, a `-c` program, --serve, anything typed into the script
# and every call of the scripts themselves start their process as always.
# Before any test imports a script: jxl_photo_common keeps the subprocess.run it
# finds (_REAL_RUN) and takes any other for a test's double.
# ---------------------------------------------------------------------------
import subprocess  # noqa: E402

import _script_host  # noqa: E402

_TESTS_DIR = os.path.normcase(os.path.dirname(os.path.abspath(__file__)))
_own_process = os.environ.get("JXLPHOTO_TESTS_OWN_PROCESS", "") not in ("", "0")
_plain_run = subprocess.run


@functools.wraps(_plain_run)
def _run_ready(*popenargs, **kwargs):
    if not _own_process and len(popenargs) == 1 \
            and os.path.normcase(sys._getframe(1).f_code.co_filename).startswith(_TESTS_DIR) \
            and _script_host.takes(popenargs[0], kwargs):
        done = _script_host.run(popenargs[0], kwargs)
        if done is not None:
            return done
    return _plain_run(*popenargs, **kwargs)


subprocess.run = _run_ready


def pytest_configure(config):
    config.addinivalue_line("markers", "own_process: the scripts this test runs get a process "
                                       "of their own, never the ready one (_script_host.py)")
    if config.getoption("--quick"):
        sys.path.insert(0, str(_REPO))
        _windows_close_at_once()
    # How long each test took: tests/times.txt, and the 20 longest at the end (_times.py).
    config.pluginmanager.register(_times.Shared(), "jxlphoto_shared")
    if not hasattr(config, "workerinput"):
        config.pluginmanager.register(_times.Times(config), "jxlphoto_times")


@pytest.fixture(autouse=True)
def _own_process_marker(request):
    global _own_process
    before = _own_process
    if request.node.get_closest_marker("own_process") is not None:
        _own_process = True
    try:
        yield
    finally:
        _own_process = before

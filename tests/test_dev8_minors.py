"""Round dev8 (2.31.2-dev8, the last pass before v2.31.2): the seven minors
of round M2's check (N1-N7) and three small items of the release review.

N1 -- the source a move releases is deleted through its held handle with
      FileDispositionInfoEx and POSIX semantics: its name goes when that
      handle closes, even while another program reads it sharing delete (a
      viewer, the shell, an antivirus); the old call is kept where the volume
      has no POSIX delete.
N2 -- elsewhere than on Windows the release compares the change time too.
N4 -- expert flags that leave a run nothing to send (`--on-imperfect list`)
      cannot stand with the row's [m]: the screens never say MOVED for it,
      the [x] entry and the gates refuse it before the HHMM.
N5 -- a source kept in a moving run gets ONE warning, and the hint
      "--delete-skipped lets --move-originals move it" only where it is true.
N6 -- --move-originals in a mode that never sends is refused up front.
N7 -- the no-djxl refusal of a moving run names the move.
B  -- the review's copy/move words, the ui_tour session of the row.

The cells that change behaviour fail on becbba5 (v2.31.2-dev7):
JXLPHOTO_SCRIPTS_UNDER_TEST=<a git archive of it>.
"""
import os
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

import test_m1_move_originals as M1
import test_m2_move_originals as M2

REPO = M1.REPO
SCRIPTS = M1.SCRIPTS
NAME, LEDGER, HOSTILE = M1.NAME, M1.LEDGER, M1.HOSTILE
DEL, MOVE, CMP = M1.DEL, M1.MOVE, M1.CMP
needs_tools, windows = M1.needs_tools, M1.windows
_md5, _run, _env = M1._md5, M1._run, M1._env

# ------------------------------------------------------------------- N1
# Another program holding a file: CreateFileW with an access and a share
# mode, until told to stop.
_GENERIC_READ, _GENERIC_WRITE = 0x80000000, 0x40000000
_SH_R, _SH_W, _SH_D = 0x1, 0x2, 0x4
_HOLDER = r'''
import ctypes, sys, time
from ctypes import wintypes
from pathlib import Path
path, access, share, ready, stop = sys.argv[1:]
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.CreateFileW.restype = wintypes.HANDLE
k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                            ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
h = k32.CreateFileW(path, int(access), int(share), None, 3, 0, None)
if h is None or h == ctypes.c_void_p(-1).value:
    Path(ready).write_text(f"failed {ctypes.get_last_error()}", encoding="utf-8")
    sys.exit(1)
Path(ready).write_text("held", encoding="utf-8")
deadline = time.monotonic() + 300
while not Path(stop).exists() and time.monotonic() < deadline:
    time.sleep(0.02)
k32.CloseHandle(h)
'''


class _Holder:
    """Another process holding `path` open (CreateFileW access, share)."""

    def __init__(self, tmp_path, path, access, share):
        tag = f"{os.getpid()}_{time.monotonic_ns()}"
        script = tmp_path / f"holder_{tag}.py"
        script.write_text(_HOLDER, encoding="utf-8")
        self.ready, self.stop_flag = tmp_path / f"ready_{tag}", tmp_path / f"stop_{tag}"
        self.p = subprocess.Popen([sys.executable, str(script), str(path), str(access),
                                   str(share), str(self.ready), str(self.stop_flag)],
                                  stdin=subprocess.DEVNULL)
        for _ in range(600):
            if self.ready.exists() and self.ready.read_text(encoding="utf-8"):
                break
            time.sleep(0.02)
        assert self.ready.read_text(encoding="utf-8") == "held", self.ready.read_text(
            encoding="utf-8")

    def close(self):
        self.stop_flag.write_text("1", encoding="utf-8")
        self.p.wait(timeout=60)


def _listed(p):
    """The name is in its folder's listing (a file whose delete is pending
    is listed although os.stat refuses it)."""
    p = Path(p)
    return p.name in os.listdir(p.parent)


@windows
@pytest.mark.parametrize("share", [_SH_R | _SH_D, _SH_R | _SH_W | _SH_D])
def test_n1_a_reader_sharing_delete_does_not_keep_the_photos_name(tmp_path, monkeypatch,
                                                                  share):
    """N1: a program that reads the photo sharing its delete (as viewers,
    the shell and antivirus programs do) does not keep its name: the source
    is moved, its name is gone at once (not "delete pending" until that
    program closes it), and a new file may take that name. The copy holds
    the photo's bytes. On becbba5 the name stayed until the reader closed."""
    enc, com, g, s, d, out, m = M1._release_env(tmp_path, monkeypatch)
    s_md5 = _md5(s)
    h = _Holder(tmp_path, s, _GENERIC_READ, share)
    try:
        assert com._release_source(g, s, d, {com.NP_PICTURE}, m, out) is None
        assert not _listed(s), "the name stays: the delete is pending"
        with pytest.raises(FileNotFoundError):
            os.stat(s)
        s.write_bytes(b"a new export")           # the name is free again
        s.unlink()
    finally:
        h.close()
    assert not _listed(s) and _md5(d) == s_md5
    M1._never_zero(s_md5, s, d)


# (which file, access, share) -> moved?  Every other handle a program may
# hold on the photo or on its copy when the release starts.
_HANDLES = [
    ("src", _GENERIC_READ, 0, False),                         # no sharing
    ("src", _GENERIC_READ, _SH_R, False),                     # read sharing only
    ("src", _GENERIC_READ, _SH_R | _SH_W, False),             # Python's open()
    ("src", _GENERIC_WRITE, _SH_R | _SH_W | _SH_D, False),    # a writer sharing all
    ("src", _GENERIC_READ, _SH_R | _SH_D, True),              # a viewer sharing delete
    ("src", _GENERIC_READ, _SH_R | _SH_W | _SH_D, True),
    ("dst", _GENERIC_READ, 0, False),                         # kept by the flush
    ("dst", _GENERIC_READ, _SH_R, False),                     # kept by the flush
    ("dst", _GENERIC_READ, _SH_R | _SH_W, True),              # Python's open(): a reader
    ("dst", _GENERIC_READ, _SH_R | _SH_W | _SH_D, True),
    ("dst", _GENERIC_WRITE, _SH_R | _SH_W | _SH_D, False),
]


@windows
@pytest.mark.parametrize("which, access, share, moved", _HANDLES)
def test_n1_every_other_handle_on_the_photo_or_its_copy(tmp_path, monkeypatch, which, access,
                                                        share, moved):
    """N1 neighbours: a handle that does not share delete (the photo), that
    writes (either file) or that does not share writing (the copy: it cannot
    be flushed, plan V11) keeps the source, said, bytes unchanged, and once
    it closes the source moves; a reader sharing delete (the photo) or
    sharing writing (the copy) lets it move, and the photo's name is gone at
    once."""
    enc, com, g, s, d, out, m = M1._release_env(tmp_path, monkeypatch)
    s_md5 = _md5(s)
    h = _Holder(tmp_path, s if which == "src" else d, access, share)
    try:
        why = com._release_source(g, s, d, {com.NP_PICTURE}, m, out)
        if moved:
            assert why is None, why
            assert not _listed(s)
        else:
            assert why and ("cannot be held" in why or "could not be flushed" in why), why
            assert _listed(s)
    finally:
        h.close()
    M1._never_zero(s_md5, s, d)
    if not moved:
        assert _md5(s) == s_md5 and _md5(d) == s_md5
    if not moved:
        assert com._release_source(g, s, d, {com.NP_PICTURE}, m, out) is None
        assert not _listed(s) and _md5(d) == s_md5


@windows
def test_n1_where_the_volume_has_no_posix_delete_the_old_call_deletes(tmp_path, monkeypatch):
    """N1's fallback: where FileDispositionInfoEx is refused as unknown (a
    volume or a Windows without POSIX delete: here an information class the
    system does not know, ERROR_INVALID_PARAMETER), the old disposition
    deletes the source through the same handle -- with a reader sharing
    delete, its name then stays until that reader closes, as before."""
    enc, com, g, s, d, out, m = M1._release_env(tmp_path, monkeypatch)
    monkeypatch.setattr(com._HeldFile, "_FILE_DISPOSITION_INFO_EX", 0x7FFF)
    s_md5 = _md5(s)
    h = _Holder(tmp_path, s, _GENERIC_READ, _SH_R | _SH_D)
    try:
        assert com._release_source(g, s, d, {com.NP_PICTURE}, m, out) is None
        assert _listed(s)                        # pending: the old semantics
    finally:
        h.close()
    assert not _listed(s) and _md5(d) == s_md5
    # Without a reader the old call deletes at once.
    enc, com, g, s, d, out, m = M1._release_env(tmp_path / "b", monkeypatch)
    assert com._release_source(g, s, d, {com.NP_PICTURE}, m, out) is None
    assert not _listed(s)


@windows
@pytest.mark.parametrize("fallback", [False, True])
def test_n1_a_read_only_photo_is_still_refused(tmp_path, monkeypatch, fallback):
    """N1 keeps the read-only refusal (no IGNORE_READONLY): the delete is
    refused through either call, the source stays, the copy too."""
    enc, com, g, s, d, out, m = M1._release_env(tmp_path, monkeypatch)
    if fallback:
        monkeypatch.setattr(com._HeldFile, "_FILE_DISPOSITION_INFO_EX", 0x7FFF)
    s_md5 = _md5(s)
    os.chmod(s, 0o444)
    try:
        why = com._release_source(g, s, d, {com.NP_PICTURE}, m, out)
        assert why and "could not be deleted" in why, why
        assert _listed(s) and _md5(s) == s_md5 and _md5(d) == s_md5
    finally:
        os.chmod(s, 0o666)


@windows
def test_n1_the_delete_goes_through_the_held_handle_after_the_compare(tmp_path, monkeypatch):
    """N1 keeps every guarantee of the hold: the delete is asked once, on
    the source's own held handle, after both files were read and compared
    equal (the copy first, the photo last); the name goes when that handle
    closes."""
    enc, com, g, s, d, out, m = M1._release_env(tmp_path, monkeypatch)
    events = []
    real_md5, real_delete, real_close = com.md5_of_file, com._HeldFile.delete, \
        com._HeldFile.close

    def md5(p):
        events.append(("read", Path(p).parent.name, type(p).__name__))
        return real_md5(p)

    def delete(self):
        events.append(("delete", Path(self.path).parent.name, self._handle is not None))
        real_delete(self)
        events.append(("listed after the delete, before the close", _listed(s)))

    def close(self):
        real_close(self)
        if self.path == str(s):
            events.append(("closed", _listed(s)))
    monkeypatch.setattr(com, "md5_of_file", md5)
    monkeypatch.setattr(com._HeldFile, "delete", delete)
    monkeypatch.setattr(com._HeldFile, "close", close)
    assert com._release_source(g, s, d, {com.NP_PICTURE}, m, out) is None
    assert events == [("read", d.parent.name, "_HeldFile"), ("read", s.parent.name, "_HeldFile"),
                      ("delete", s.parent.name, True),
                      ("listed after the delete, before the close", True),
                      ("closed", False)], events


@needs_tools
@windows
def test_n1_a_viewer_on_the_photo_does_not_stop_the_next_runs(tmp_path):
    """N1, the checker's repro: a program reads the photo sharing delete
    during the moving run and the two runs after it. The photo moves, its
    name is gone at once, and the next plain and moving runs end rc 0 with
    no UNREADABLE and no REFUSING (on becbba5: rc 1, both)."""
    root, src, jf, args, s, d = M1._m6(tmp_path)
    s_md5 = _md5(s)
    h = _Holder(tmp_path, s, _GENERIC_READ, _SH_R | _SH_D)
    try:
        rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, "--sync", *DEL, *MOVE)
        assert rc == 0 and "ORIGINAL MOVED | " + NAME in out, out[-3000:]
        assert not _listed(s)
        for extra in ([], [*DEL, *MOVE, "--delete-skipped"]):
            rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, "--sync", *extra)
            assert rc == 0, out[-3000:]
            assert "UNREADABLE" not in out and "REFUSING" not in out, out[-3000:]
    finally:
        h.close()
    assert not _listed(s) and _md5(d) == s_md5
    M1._never_zero(s_md5, s, d)


_K5B = r'''
import importlib.util, os, runpy, sys, time
from pathlib import Path
scripts, flag, *argv = sys.argv[1:]
spec = importlib.util.spec_from_file_location("jxl_photo_common", scripts + "/jxl_photo_common.py")
com = importlib.util.module_from_spec(spec)
sys.modules["jxl_photo_common"] = com
spec.loader.exec_module(com)
real_delete = com._HeldFile.delete
def delete(self):
    real_delete(self)
    Path(flag).write_text("K5b", encoding="utf-8")
    while True:
        time.sleep(1)
com._HeldFile.delete = delete
sys.argv = [scripts + "/jxl_tiff_encoder.py", *argv]
runpy.run_path(sys.argv[0], run_name="__main__")
'''


@needs_tools
@windows
@pytest.mark.parametrize("viewer", [False, True])
def test_n1_a_real_kill_after_the_delete_is_asked(tmp_path, viewer):
    """N1, K5b: taskkill /F /T right after the delete was set through the
    held handle, before it closed (with and without a reader sharing delete
    on the photo). The kill closes the handle: the photo's name is gone, the
    copy holds its bytes with its line (state 5). The next three runs (plain,
    the move, the move again) end rc 0 and change nothing of that."""
    root, src, jf, args, s, d = M1._m6(tmp_path)
    s_md5 = _md5(s)
    h = _Holder(tmp_path, s, _GENERIC_READ, _SH_R | _SH_D) if viewer else None
    try:
        wrapper = tmp_path / "k5b.py"
        wrapper.write_text(_K5B, encoding="utf-8")
        flag = tmp_path / "k5b.flag"
        p = subprocess.Popen([sys.executable, str(wrapper), str(SCRIPTS), str(flag),
                              *[str(a) for a in (*args, *CMP, "--sync", *DEL, *MOVE)]],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             stdin=subprocess.DEVNULL, env=_env(tmp_path))
        try:
            for _ in range(6000):
                if flag.exists() or p.poll() is not None:
                    break
                time.sleep(0.05)
            assert flag.exists(), f"K5b never reached (rc {p.poll()})"
        finally:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
            p.wait(timeout=60)
        time.sleep(0.5)
        assert not _listed(s), "the photo's name stays after the kill"
        assert d.is_file() and _md5(d) == s_md5 and NAME in M1._ledger_names(jf)
        for extra in ([], [*DEL, *MOVE, "--delete-skipped"], [*DEL, *MOVE, "--delete-skipped"]):
            rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, "--sync", *extra)
            assert rc == 0, out[-3000:]
            assert "REFUSING" not in out and "UNREADABLE" not in out, out[-3000:]
            M1._never_zero(s_md5, s, d)
    finally:
        if h is not None:
            h.close()
    assert not _listed(s) and _md5(d) == s_md5
    assert (jf / Path(NAME).with_suffix(".jxl")).is_file()


# ------------------------------------------------------------------- N2
def test_n2_elsewhere_the_change_time_is_compared_too(tmp_path, monkeypatch):
    """N2: without the hold (any system but Windows) a write in place with
    the date put back moves the change time, which no program can set back:
    the release's identity holds it there; on Windows (the hold refuses
    the write) it stays volume, id, size and date."""
    enc, com, g, s, d, out, m = M1._release_env(tmp_path, monkeypatch)
    a = types.SimpleNamespace(st_dev=1, st_ino=2, st_size=3, st_mtime_ns=4, st_ctime_ns=5)
    b = types.SimpleNamespace(**{**vars(a), "st_ctime_ns": 6})
    assert com._release_identity(a, posix=True) != com._release_identity(b, posix=True)
    assert com._release_identity(a, posix=False) == com._release_identity(b, posix=False) \
        == (1, 2, 3, 4)
    assert com._release_identity(a) == com._release_identity(a, posix=os.name != "nt")


@pytest.mark.skipif(os.name == "nt", reason="POSIX change time (no hold there)")
@pytest.mark.parametrize("which", ["src", "dst"])
def test_n2_a_file_rewritten_in_place_after_its_read_is_seen(tmp_path, monkeypatch, which):
    """N2, the checker's repro (POSIX only): the copy, or the photo, written
    in place right after its read, same size, its date put back: the source
    stays."""
    enc, com, g, s, d, out, m = M1._release_env(tmp_path, monkeypatch)
    M2._not_held(com, monkeypatch)
    s_md5 = _md5(s)
    target = str(s if which == "src" else d)
    real = com.md5_of_file

    def md5(p):
        r = real(p)
        if str(p) == target:
            M2._flip_keepdate(target)
        return r
    monkeypatch.setattr(com, "md5_of_file", md5)
    why = com._release_source(g, s, d, {com.NP_PICTURE}, m, out)
    assert why and "changed while they were compared" in why, why
    assert s.is_file()
    M1._never_zero(s_md5, s, d)


# ------------------------------------------------------------------- N4
_FULL = {"delete_source": True, "on_imperfect": "complete", "move_originals": True}
# Expert flags that leave a sending row nothing to send (the encoder refuses
# --move-originals then, exit 2), and some that still send.
_SEND_NOTHING = ["--on-imperfect list", "--on-imperfect complete --on-imperfect list",
                 "--on-left-out list --on-content-out list --on-failed list",
                 "--on-imperfect list --on-failed list", "--sync --on-imperfect list"]
_STILL_SENDS = ["", "--sync", "--on-imperfect all", "--on-failed send",
                "--on-imperfect list --on-failed send", "--on-content-out list",
                "--on-left-out send --on-content-out list"]


def _child_moves(wp, argv):
    """What the encoder does with this argv: (it moves, it refuses)."""
    enc = M1._load("jxl_tiff_encoder")
    ns = enc.build_parser().parse_args(argv[2:])
    sends = wp._common._send_classes(ns.on_imperfect or "list", ns.on_left_out,
                                     ns.on_content_out, ns.on_failed)
    return bool(ns.move_originals and sends), bool(ns.move_originals and not sends)


@pytest.mark.parametrize("flags", _SEND_NOTHING + _STILL_SENDS)
@pytest.mark.parametrize("row", ["complete", "all"])
def test_n4_the_screens_say_moved_only_when_the_child_moves(tmp_path, monkeypatch, flags, row):
    """N4: with [D], the row on complete/all and [m], expert flags that send
    nothing (typed after the row's choice, they win) give no MOVED on the
    review, the summary or the time screen, no --move-originals on the
    command line, and the gates refuse the run before the HHMM, naming the
    flags. Flags that still send keep the move, the words and the argv. In
    every case the screens say MOVED exactly when the encoder moves, and the
    encoder never gets a move it refuses."""
    wp, menu, _wf = M2._wizard(tmp_path, monkeypatch)
    wf = _wf(adv={**_FULL, "on_imperfect": row})
    wf["expert_flags"] = flags
    argv = M2._argv(wp, menu, wf)
    argv = argv + wp._split_expert_flags(flags)          # applied last, as the run does
    moves, refuses = _child_moves(wp, argv)
    assert not refuses, argv
    stop = flags in _SEND_NOTHING
    assert moves is (not stop), (flags, argv)
    said = "MOVED" in menu._imperfect_row(wf, True)[2]
    monkeypatch.setattr(menu, "_count_origin_files", lambda w, mode: 3)
    info = " ".join(menu._summary_info(wf))
    assert ("ORIGINALS are MOVED" in info) is moves
    assert ("will be MOVED" in wp._hhmm_delete_text(wf)) is moves
    problem = wp._registry_rule_problem(wf)
    if stop:
        assert "refused: the expert flags send nothing" in menu._imperfect_row(wf, True)[2]
        assert problem and "override the 'Imperfect photos' row" in problem, problem
        assert wp._move_stopped_by_flags(wf)
    else:
        assert said and problem is None, problem


def test_n4_the_gates_refuse_it_before_the_hhmm(tmp_path, monkeypatch):
    """N4: the run's gates (the "common" path every run takes before its
    time confirmation) refuse [m] with flags that send nothing, and say why."""
    wp, menu, _wf = M2._wizard(tmp_path, monkeypatch)
    errors = []
    monkeypatch.setattr(menu, "_print_error", lambda t: errors.append(t))
    wf = _wf(adv=dict(_FULL))
    wf["input_dir"] = str(tmp_path)
    wf["expert_flags"] = "--on-imperfect list"
    assert wp._job_gates(menu, wf, "common") is True
    assert errors and "--on-imperfect list" in errors[-1] and "--move-originals" in errors[-1]
    errors.clear()
    wf["expert_flags"] = "--sync"
    assert wp._job_gates(menu, wf, "common") is False, errors


def test_n4_the_x_entry_and_the_row_refuse_the_pair(tmp_path, monkeypatch):
    """N4 at the review: such flags typed after [m] are not taken ("Expert
    flags not changed"); [m] answered while such flags are set is not kept
    (a warning says why; the row copies, as the flags list)."""
    wp, menu, _wf = M2._wizard(tmp_path, monkeypatch)
    wf = _wf(adv=dict(_FULL))
    why = wp._move_stopped_by_flags(wf, "--on-imperfect list")
    assert why and "--on-imperfect list" in why
    assert wp._expert_flags_problem("tiff", "jxl", "--on-imperfect list") is None
    assert wp._move_stopped_by_flags(wf, "--on-imperfect all") is None
    # Without [m] the flags are taken as before.
    assert wp._move_stopped_by_flags(_wf(adv={"delete_source": True,
                                              "on_imperfect": "complete"}),
                                     "--on-imperfect list") is None
    w2 = _wf(adv={"delete_source": True})
    w2["expert_flags"] = "--on-imperfect list"
    menu._ui = wp.ScriptedUI({"review.imperfect": ["2"], "review.imperfect_move": ["m"]})
    menu._imperfect_row(w2, True)[3]()
    assert "move_originals" not in w2["advanced_options"]
    assert any(t.startswith("WARNING: Not moved: the expert flags (--on-imperfect list)")
               for t in menu._ui.output), menu._ui.output


@needs_tools
def test_n4_the_wizards_argv_runs_in_the_real_encoder(tmp_path, monkeypatch):
    """N4 through the real encoder (--dry-run, the checker's 70 argvs): the
    wizard's argv with flags that send nothing no longer exits 2 (no move is
    on it; the wizard refuses the run itself), and one that still sends
    simulates the move."""
    wp, menu, _wf = M2._wizard(tmp_path, monkeypatch)
    root, src, jf, args = M1._layout(tmp_path / "t", "m6")
    M1._layered(src / NAME)
    for flags, words in (("--on-imperfect list", None),
                         ("--on-failed send", "would move the original")):
        wf = _wf(adv=dict(_FULL))
        wf["input_dir"] = str(root)
        wf["expert_flags"] = flags
        argv = M2._argv(wp, menu, wf) + wp._split_expert_flags(flags)
        rc, out = _run(tmp_path, *argv[1:], "--dry-run")
        assert rc == 0, out[-3000:]
        assert ("--move-originals" in argv) is (words is not None)
        if words:
            assert words in out, out[-3000:]
    assert (src / NAME).is_file() and not jf.exists()


# ------------------------------------------------------------------- N5
@needs_tools
def test_n5_a_kept_source_without_delete_skipped_has_one_warning(tmp_path):
    """N5 (V4, state 1): the original copied by an earlier run, its JXL up to
    date; a moving run without --delete-skipped keeps the source with ONE
    WARNING (ORIGINAL COPIED, SOURCE KEPT, whose reason says that
    --delete-skipped lets it move); the gate's line is INFO. On becbba5 the
    gate's line was a second WARNING."""
    root, src, jf, args, s, d = M1._m6(tmp_path)
    s_md5 = _md5(s)
    M1._copy_run(tmp_path, [*args, "--sync"])
    assert d.is_file()
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, "--sync", *DEL, *MOVE)
    assert rc == 0 and s.is_file(), out[-3000:]
    w = M2._warnings_naming(out, NAME)
    assert len(w) == 1 and "ORIGINAL COPIED, SOURCE KEPT" in w[0], w
    assert "--delete-skipped lets --move-originals move it" in w[0], w
    assert "| INFO |   KEEP source until its original is sent (up to date" in out, out[-3000:]
    # The hint is true: with --delete-skipped it moves.
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, "--sync", *DEL, *MOVE,
                   "--delete-skipped")
    assert rc == 0 and not s.exists() and _md5(d) == s_md5, out[-3000:]


@needs_tools
def test_n5_a_re_export_gets_no_untrue_hint(tmp_path):
    """N5 (H1 in the owner's layout, mode 7 with a subfolder, no
    --delete-skipped): the photo moved, exported again, then two moving
    runs. In the second (its JXL now up to date) ONE WARNING names it,
    ORIGINAL NOT SENT; "--delete-skipped lets --move-originals move it"
    is said nowhere (it would not: an older original is there)."""
    root, src, jf, args = M1._layout(tmp_path, "m7-sub")
    s = M1._layered(src / NAME, 1)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, "--sync", *DEL, *MOVE)
    assert rc == 0 and not s.exists(), out[-3000:]
    M1._layered(src / NAME, 5)
    M1._shift(src / NAME, 10)
    for _ in range(2):
        rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, "--sync", *DEL, *MOVE)
        assert rc == 0 and s.is_file(), out[-3000:]
        w = M2._warnings_naming(out, NAME)
        assert len(w) == 1 and "ORIGINAL NOT SENT" in w[0], w
        assert "--delete-skipped lets --move-originals move it" not in out


@needs_tools
def test_n5_a_class_the_run_does_not_send_gets_the_true_hint(tmp_path):
    """N5: a photo whose JXL leaves only metadata out, in a moving run on
    'complete' (which does not send it), JXL up to date, no
    --delete-skipped: the gate's WARNING says the source stays with
    --delete-skipped too (it does: nothing moves it); becbba5 said
    --delete-skipped would move it."""
    root, src, jf, args, s, d = M1._m6(tmp_path, maker=lambda p: M1._tiff(p, 1, M1._DNG))
    s_md5 = _md5(s)
    M1._copy_run(tmp_path, [*args, "--sync"])
    for extra in ([], ["--delete-skipped"]):
        rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, "--sync", *DEL, *MOVE,
                       *extra)
        assert rc == 0 and s.is_file() and _md5(s) == s_md5, out[-3000:]
        assert "--delete-skipped lets --move-originals move it" not in out, out[-3000:]
        if not extra:
            assert ("its JXL leaves something out (listed): the source stays with "
                    "--delete-skipped too") in out, out[-3000:]
    assert not d.exists()


# ------------------------------------------------------------------- N6
@needs_tools
def test_n6_a_mode_that_sends_still_takes_it(tmp_path):
    """N6's neighbour: mode 0 WITH an output folder sends (and moves);
    only the modes that never send refuse --move-originals (the V17 test)."""
    src = tmp_path / HOSTILE / "Export_TIFF"
    s = M1._layered(src / NAME)
    s_md5 = _md5(s)
    outdir = tmp_path / HOSTILE / "JXL [o]"
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", src, outdir, "--mode", "0", *CMP, *DEL,
                   *MOVE)
    assert rc == 0 and not s.exists() and _md5(outdir / NAME) == s_md5, out[-3000:]


@pytest.mark.parametrize("mode", ["3", "4", "8", "0"])
def test_n6_the_refusal_comes_before_anything(tmp_path, mode):
    """N6: refused by the parser (exit 2) with --dry-run too, before any
    tool is looked for; the words name the mode and why."""
    src = tmp_path / HOSTILE / "Export_TIFF"
    src.mkdir(parents=True)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", src, "--mode", mode, *CMP, *DEL, *MOVE,
                   "--dry-run")
    assert rc == 2, out[-3000:]
    assert f"in mode {mode}" in out and "nothing could move" in out, out[-3000:]


# ------------------------------------------------------------------- N7
_NO_DJXL = r'''
import os, runpy, shutil, sys
real = shutil.which
shutil.which = lambda name, *a, **k: None if os.path.basename(str(name)).lower().startswith(
    "djxl") else real(name, *a, **k)
sys.argv = [sys.argv[1], *sys.argv[2:]]
runpy.run_path(sys.argv[0], run_name="__main__")
'''


@needs_tools
@pytest.mark.parametrize("move", [True, False])
def test_n7_the_no_djxl_refusal_names_the_move(tmp_path, move):
    """N7: a moving run without djxl is refused up front (exit 1, nothing
    written) and the message names --move-originals; a deleting run that
    does not move keeps its words of before."""
    root, src, jf, args, s, d = M1._m6(tmp_path)
    wrapper = tmp_path / "nodjxl.py"
    wrapper.write_text(_NO_DJXL, encoding="utf-8")
    r = subprocess.run([sys.executable, str(wrapper), str(SCRIPTS / "jxl_tiff_encoder.py"),
                        *[str(a) for a in (*args, *CMP, "--sync", *DEL,
                                           *(MOVE if move else []))]],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=600, env=_env(tmp_path), stdin=subprocess.DEVNULL)
    out = r.stdout + r.stderr
    assert r.returncode == 1 and s.is_file() and not jf.exists(), out[-3000:]
    if move:
        assert "This run needs djxl in PATH: --move-originals decodes the JXL" in out, out
    else:
        assert ("This run needs djxl in PATH: --verify-roundtrip and the --provenance adopt "
                "scan both decode each JXL back") in out, out


# -------------------------------------------------------------------- B
def test_b_the_copy_or_move_words_have_no_before(tmp_path, monkeypatch):
    """The release review's A1: "(as before)" spoke of a build that was
    never published: gone from the copy/move question and its note."""
    wp, menu, _wf = M2._wizard(tmp_path, monkeypatch)
    wf = _wf(adv={"delete_source": True})
    seen = {}
    ui = wp.ScriptedUI({"review.imperfect": ["2"], "review.imperfect_move": ["c"]})
    real = ui.choose

    def choose(qid, prompt, options, *a, **k):
        seen[qid] = [o[1] for o in options]
        return real(qid, prompt, options, *a, **k)
    ui.choose = choose
    menu._ui = ui
    menu._imperfect_row(wf, True)[3]()
    assert seen["review.imperfect_move"][0] == "Copy: the source stays"
    assert not any("(as before)" in t for t in ui.output), ui.output
    assert any(t.startswith("Copy keeps the original where it is too. Move leaves")
               for t in ui.output), ui.output


def test_b_ui_tour_has_a_session_for_the_imperfect_row(tmp_path):
    """The release review's A2: tools/ui_tour.py enters the review's
    Imperfect photos row, answers [m], sees MOVED, then [c]."""
    out = tmp_path / HOSTILE / "tour"
    r = subprocess.run([sys.executable, str(REPO / "tools" / "ui_tour.py"), "--out", str(out),
                        "28_job_imperfect_move"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=300,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert r.returncode == 0 and "rc   0" in r.stdout, r.stdout + r.stderr
    text = (out / "screens" / "28_job_imperfect_move.txt").read_text(encoding="utf-8")
    assert "Copy or move the original?" in text
    assert "complete destination: the original MOVED" in text
    assert "complete destination: the original copied" in text

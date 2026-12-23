"""Round M2 (2.31.2-dev7): the four minors of round M1's check, then the
user's side of --move-originals (the wizard's [c]/[m] question, the preset
key advanced.move_originals, the help and the docs).

m1 -- the release's final check sees a source (or copy) rewritten in place
during the compare with its size and date put back: the copy is read first
and the source last, each through a handle held until the source is deleted
(on Windows no other program can write, rename over or delete either
meanwhile; the source is deleted through its own handle), and the file ids
are compared with the sizes and dates. The three plants of the M1 checker's
mchk_rows.py (swap_src_in_read_keepdate, swap_copy_in_read_keepdate,
replace_src_in_read_keepdate) keep the source.

The cells that change behaviour fail on 60460c8 (v2.31.2-dev6):
JXLPHOTO_SCRIPTS_UNDER_TEST=<a git archive of it>.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

import test_m1_move_originals as M1

REPO = M1.REPO
SCRIPTS = M1.SCRIPTS
NAME, LEDGER = M1.NAME, M1.LEDGER
DEL, MOVE, CMP = M1.DEL, M1.MOVE, M1.CMP
needs_tools, windows = M1.needs_tools, M1.windows
_md5, _run, _env = M1._md5, M1._run, M1._env


def _flip_keepdate(p, at=300):
    """Another program's same-size edit of `p`, its date put back to the
    nanosecond (raises OSError when the file cannot be written)."""
    st = os.stat(p)
    raw = bytearray(Path(p).read_bytes())
    raw[at] ^= 1
    Path(p).write_bytes(bytes(raw))
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))


def _replace_keepdate(p, at=300):
    """An exiftool -P style rewrite: a new file renamed over `p`, same size,
    the old date put back."""
    st = os.stat(p)
    raw = bytearray(Path(p).read_bytes())
    raw[at] ^= 1
    tmp = str(p) + "_exiftool_tmp"
    Path(tmp).write_bytes(bytes(raw))
    os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))
    try:
        os.replace(tmp, p)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


# ------------------------------------------------------------------- m1
# The M1 checker's three plants (mchk_rows.py), run inside the release's
# whole read of the named file: the source or the copy changed right after
# its read, the date put back. dev6 deleted the source in all three.
_PLANTS = {
    "swap_src_in_read_keepdate": ("src", _flip_keepdate),
    "swap_copy_in_read_keepdate": ("dst", _flip_keepdate),
    "replace_src_in_read_keepdate": ("src", _replace_keepdate),
}


@pytest.mark.parametrize("plant", list(_PLANTS))
def test_m1_the_checkers_three_plants_keep_the_source(tmp_path, monkeypatch, plant):
    """m1: each plant runs in the release's read of its file (as in the
    checker's wrapper: not caught there, so a write refused while the file
    is held ends the compare). The source stays, and its bytes are its
    bytes; the copy is untouched."""
    enc, com, g, s, d, out, m = M1._release_env(tmp_path, monkeypatch)
    s_md5, d_md5 = _md5(s), _md5(d)
    which, act = _PLANTS[plant]
    target = str(s if which == "src" else d)
    real = com.md5_of_file

    def md5(p):
        r = real(p)
        if str(p) == target:
            act(target)
        return r
    monkeypatch.setattr(com, "md5_of_file", md5)
    why = com._release_source(g, s, d, {com.NP_PICTURE}, m, out)
    assert why, "the source was deleted"
    assert s.is_file() and d.is_file()
    M1._never_zero(s_md5, s, d)
    if os.name == "nt":
        # Held: the other program's change was refused.
        assert _md5(s) == s_md5 and _md5(d) == d_md5, why


_WRITER = r'''
import os, sys, time
from pathlib import Path
path, how, flag = sys.argv[1:]
deadline = time.monotonic() + 20
done = "refused"
while time.monotonic() < deadline and not os.path.exists(flag + ".stop"):
    try:
        st = os.stat(path)
        raw = bytearray(Path(path).read_bytes()) if how != "write_only" else None
        if how == "replace":
            raw[300] ^= 1
            Path(path + ".n").write_bytes(bytes(raw))
            os.utime(path + ".n", ns=(st.st_atime_ns, st.st_mtime_ns))
            os.replace(path + ".n", path)
        else:
            with open(path, "r+b") as f:
                f.seek(300)
                b = f.read(1)
                f.seek(300)
                f.write(bytes([b[0] ^ 1]))
            os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
        done = "written"
        break
    except OSError:
        time.sleep(0.005)
Path(flag).write_text(done, encoding="utf-8")
'''


@windows
@pytest.mark.parametrize("which, how", [("src", "inplace"), ("dst", "inplace"),
                                        ("src", "replace"), ("dst", "replace")])
def test_m1_another_process_cannot_change_a_file_while_it_is_compared(tmp_path, monkeypatch,
                                                                     which, how):
    """m1, the real shape: ANOTHER process tries again and again to rewrite
    the source or the copy (same size, its date put back; in place or a new
    file renamed over it) while the release reads them. Every try is refused
    while the file is held, so the bytes compared are the bytes deleted: the
    source goes only when the copy holds its last bytes."""
    enc, com, g, s, d, out, m = M1._release_env(tmp_path, monkeypatch)
    s_md5 = _md5(s)
    target = s if which == "src" else d
    script = tmp_path / "writer.py"
    script.write_text(_WRITER, encoding="utf-8")
    flag = tmp_path / "writer.flag"
    real = com.md5_of_file
    procs = []

    def md5(p):
        if str(p) == str(target) and not procs:
            procs.append(subprocess.Popen([sys.executable, str(script), str(target), how,
                                           str(flag)], stdin=subprocess.DEVNULL))
            time.sleep(1.0)              # the writer tries while the file is held
        return real(p)
    monkeypatch.setattr(com, "md5_of_file", md5)
    at_delete = {}
    real_delete = com._HeldFile.delete

    def delete(self):
        # Right before the source is deleted (both still held): the writer
        # is stopped, and what it managed and the copy's bytes are noted.
        Path(str(flag) + ".stop").write_text("", encoding="utf-8")
        for p in procs:
            p.wait(timeout=60)
        at_delete["writer"] = flag.read_text(encoding="utf-8")
        at_delete["copy"] = _md5(d)
        return real_delete(self)
    monkeypatch.setattr(com._HeldFile, "delete", delete)
    try:
        why = com._release_source(g, s, d, {com.NP_PICTURE}, m, out)
    finally:
        Path(str(flag) + ".stop").write_text("", encoding="utf-8")
        for p in procs:
            p.wait(timeout=60)
    assert procs
    M1._never_zero(s_md5, s, d)
    # Held during the whole compare: every try of the other process was
    # refused, and the copy held the source's bytes when the source went.
    assert why is None, why
    assert at_delete == {"writer": "refused", "copy": s_md5}, at_delete
    assert not s.exists()


def _not_held(com, monkeypatch):
    """The release as on a system where a file cannot be held (a plain
    read): only the file ids, sizes and dates guard the compare."""
    class Plain(os.PathLike):
        def __init__(self, path, delete=False):
            self.path = str(path)
            self._f = open(self.path, "rb")

        def __fspath__(self):
            return self.path

        def __str__(self):
            return self.path

        def held_reader(self):
            return self._f

        def stat(self):
            return os.stat(self.path) if self._f.closed else os.fstat(self._f.fileno())

        def delete(self):
            self._f.close()
            os.unlink(self.path)

        def close(self):
            self._f.close()
    monkeypatch.setattr(com, "_HeldFile", Plain)


def test_m1_a_file_renamed_over_with_its_date_is_seen_by_its_id(tmp_path, monkeypatch):
    """m1 without the hold (the fallback): a rewrite that renames a new
    file over the source or the copy (exiftool -P, most editors), same size,
    the date put back, has another file id: the source stays."""
    for which in ("src", "dst"):
        enc, com, g, s, d, out, m = M1._release_env(tmp_path / which, monkeypatch)
        _not_held(com, monkeypatch)
        s_md5 = _md5(s)
        target = str(s if which == "src" else d)
        real = com.md5_of_file

        def md5(p, target=target, real=real):
            r = real(p)
            if str(p) == target:
                p.close()               # a plain reader lets the rename through
                _replace_keepdate(target)
            return r
        monkeypatch.setattr(com, "md5_of_file", md5)
        why = com._release_source(g, s, d, {com.NP_PICTURE}, m, out)
        assert why and "changed while they were compared" in why, why
        assert s.is_file()
        M1._never_zero(s_md5, s, d)
        monkeypatch.undo()


def test_m1_the_copy_is_read_first_and_the_source_last(tmp_path, monkeypatch):
    """m1: the copy is read first and the source last, under the ledger's
    lock, each through the handle the release holds (never opened again)."""
    enc, com, g, s, d, out, m = M1._release_env(tmp_path, monkeypatch)
    order = []
    real = com.md5_of_file

    def md5(p):
        order.append((Path(p).name, type(p).__name__, os.path.exists(
            str(d.parent / (LEDGER + ".lock")))))
        return real(p)
    monkeypatch.setattr(com, "md5_of_file", md5)
    assert com._release_source(g, s, d, {com.NP_PICTURE}, m, out) is None
    assert [(n, t) for n, t, _l in order] == [(NAME, "_HeldFile"), (NAME, "_HeldFile")]
    assert all(lk for _n, _t, lk in order)
    assert not s.exists() and d.is_file()


@windows
def test_m1_a_program_holding_the_file_open_keeps_the_source(tmp_path, monkeypatch):
    """m1 neighbours: a program that holds the source or the copy open for
    writing (a second handle opened before the compare), or a writable
    mapping of it, keeps the source -- the hold cannot be taken."""
    import mmap
    for which in ("src", "dst", "map"):
        enc, com, g, s, d, out, m = M1._release_env(tmp_path / which, monkeypatch)
        target = d if which == "dst" else s
        f = open(target, "r+b")
        mp = None
        if which == "map":
            mp = mmap.mmap(f.fileno(), 0)
            f.close()
        try:
            why = com._release_source(g, s, d, {com.NP_PICTURE}, m, out)
        finally:
            if mp is not None:
                mp.close()
            else:
                f.close()
        assert why and "cannot be held" in why, why
        assert s.is_file() and d.is_file()
        # Free again: it moves.
        assert com._release_source(g, s, d, {com.NP_PICTURE}, m, out) is None
        assert not s.exists()
        monkeypatch.undo()


@windows
def test_m1_a_hard_link_made_during_the_compare_cannot_write_it(tmp_path, monkeypatch):
    """m1 neighbour: a hard link to the source made while it is held, and a
    write through it: refused (the hold is the file's, whatever its name);
    the source's name goes, its bytes stay under the link and in the copy."""
    enc, com, g, s, d, out, m = M1._release_env(tmp_path, monkeypatch)
    s_md5 = _md5(s)
    link = tmp_path / "link.tif"
    real = com.md5_of_file
    tried = []

    def md5(p):
        r = real(p)
        if str(p) == str(s):
            os.link(str(s), str(link))
            try:
                with open(link, "r+b") as f:
                    f.write(b"X")
                tried.append("written")
            except OSError:
                tried.append("refused")
        return r
    monkeypatch.setattr(com, "md5_of_file", md5)
    assert com._release_source(g, s, d, {com.NP_PICTURE}, m, out) is None
    assert tried == ["refused"]
    assert not s.exists() and _md5(link) == s_md5 == _md5(d)


@windows
def test_m1_a_write_through_a_junction_or_a_subst_name_is_refused(tmp_path, monkeypatch):
    """m1 neighbour: the source reached through a junction to its folder
    while it is held: a write by that name is refused too."""
    enc, com, g, s, d, out, m = M1._release_env(tmp_path, monkeypatch)
    s_md5 = _md5(s)
    junction = tmp_path / "J"
    r = subprocess.run(["cmd", "/c", "mklink", "/J", str(junction), str(s.parent)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        pytest.skip(f"no junction: {r.stdout} {r.stderr}")
    real = com.md5_of_file
    tried = []

    def md5(p):
        res = real(p)
        if str(p) == str(s):
            try:
                _flip_keepdate(junction / NAME)
                tried.append("written")
            except OSError:
                tried.append("refused")
        return res
    monkeypatch.setattr(com, "md5_of_file", md5)
    try:
        assert com._release_source(g, s, d, {com.NP_PICTURE}, m, out) is None
    finally:
        os.rmdir(junction)
    assert tried == ["refused"]
    assert not s.exists() and _md5(d) == s_md5


@needs_tools
@windows
@pytest.mark.parametrize("plant", ["swap_src_in_read_keepdate", "swap_copy_in_read_keepdate",
                                   "replace_src_in_read_keepdate"])
def test_m1_the_checkers_plants_through_a_real_run(tmp_path, plant):
    """m1: the checker's plants as it ran them (a wrapper that patches the
    release's md5_of_file before the encoder loads; the N-th whole read of
    the release), in a real moving run: the source stays every time."""
    root, src, jf, args, s, d = M1._m6(tmp_path)
    s_md5 = _md5(s)
    wrapper = tmp_path / "plant.py"
    wrapper.write_text(_CHECKER_PLANT, encoding="utf-8")
    r = subprocess.run([sys.executable, str(wrapper), str(SCRIPTS), plant,
                        "jxl_tiff_encoder.py", *[str(a) for a in args], *CMP, "--sync", *DEL,
                        *MOVE], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=900, env=_env(tmp_path),
                       stdin=subprocess.DEVNULL)
    text = r.stdout + r.stderr
    assert "Traceback (most recent call last)" not in text, text[-3000:]
    assert s.is_file() and d.is_file(), text[-3000:]
    assert _md5(s) == s_md5
    assert "ORIGINAL COPIED, SOURCE KEPT | " + NAME in text, text[-3000:]
    assert "ORIGINAL MOVED" not in text


# The M1 checker's plants (261219_move_M1_checker_scripts\mchk_lib.py), the
# release's md5_of_file counted as it counted it: read 1 and read 2.
_CHECKER_PLANT = r'''
import importlib.util, os, runpy, sys
from pathlib import Path
scripts, plant, script, *argv = sys.argv[1:]
spec = importlib.util.spec_from_file_location("jxl_photo_common", scripts + "/jxl_photo_common.py")
com = importlib.util.module_from_spec(spec)
sys.modules["jxl_photo_common"] = com
spec.loader.exec_module(com)
inrel = {"on": False}
_rl = com._release_locked
def _release_locked(g, source, dest, mark):
    inrel["on"] = True
    try:
        return _rl(g, source, dest, mark)
    finally:
        inrel["on"] = False
com._release_locked = _release_locked
def flip(p, at=300):
    b = bytearray(Path(p).read_bytes()); b[at] ^= 1
    st = os.stat(p)
    Path(p).write_bytes(bytes(b))
    return st
_md5 = com.md5_of_file
reads = {"n": 0}
def md5_of_file(p):
    if inrel["on"]:
        reads["n"] += 1
        if plant == "swap_src_in_read_keepdate" and reads["n"] == 1:
            r = _md5(p)
            st = flip(p); os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
            return r
        if plant == "swap_copy_in_read_keepdate" and reads["n"] == 2:
            r = _md5(p)
            st = flip(p); os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
            return r
        if plant == "replace_src_in_read_keepdate" and reads["n"] == 1:
            r = _md5(p)
            st = os.stat(p)
            b = bytearray(Path(p).read_bytes()); b[300] ^= 1
            tmpn = str(p) + "_exiftool_tmp"
            Path(tmpn).write_bytes(bytes(b))
            os.utime(tmpn, ns=(st.st_atime_ns, st.st_mtime_ns))
            os.replace(tmpn, p)
            return r
    return _md5(p)
com.md5_of_file = md5_of_file
sys.argv = [scripts + "/" + script, *argv]
runpy.run_path(sys.argv[0], run_name="__main__")
'''


# ------------------------------------------------------------------- m2
# m2: in a moving run the JXL of a photo whose source may be released is
# pixel-checked, as a run that copies checks every page it writes: every
# page (written this run or skipped) at the gate's thresholds. dev6 decoded
# only the perfect photo's JXL in a deleting run, with or without the move.
_DECODE = r'''
import importlib.util, os, runpy, sys, threading
from pathlib import Path
scripts, script, *argv = sys.argv[1:]
spec = importlib.util.spec_from_file_location("jxl_photo_common", scripts + "/jxl_photo_common.py")
com = importlib.util.module_from_spec(spec)
sys.modules["jxl_photo_common"] = com
spec.loader.exec_module(com)
LOG, SPOIL, HOW = (os.environ.get(k, "") for k in ("M2_LOG", "M2_SPOIL", "M2_HOW"))
real = com._decode_jxl_for_verify
lock = threading.Lock()         # two appends at once lose a line on Windows
def decode(g, jxl_path, *a, **k):
    with lock, open(LOG, "a", encoding="utf-8") as f:
        f.write(Path(jxl_path).name + "\n")
    if SPOIL and SPOIL in Path(jxl_path).name:
        if HOW == "raise":
            raise RuntimeError("djxl failed (planted)")
        dec = real(g, jxl_path, *a, **k).copy()
        dec[...] = 0
        return dec
    return real(g, jxl_path, *a, **k)
com._decode_jxl_for_verify = decode
sys.argv = [scripts + "/" + script, *argv]
runpy.run_path(sys.argv[0], run_name="__main__")
'''


def _decode_run(tmp_path, args, spoil="", how=""):
    """A run of the encoder that logs each JXL its pixel checks decode (and
    spoils the decode of a JXL whose name holds `spoil`: all zeros, or a
    decode that fails with how="raise"). (rc, text, decoded names)."""
    wrapper = tmp_path / "decode.py"
    wrapper.write_text(_DECODE, encoding="utf-8")
    log = tmp_path / "decoded.txt"
    log.unlink(missing_ok=True)
    log.write_text("", encoding="utf-8")
    r = subprocess.run([sys.executable, str(wrapper), str(SCRIPTS), "jxl_tiff_encoder.py",
                        *[str(a) for a in args]], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=900,
                       env=_env(tmp_path, M2_LOG=str(log), M2_SPOIL=spoil, M2_HOW=how),
                       stdin=subprocess.DEVNULL)
    text = r.stdout + r.stderr
    assert "Traceback (most recent call last)" not in text, text[-4000:]
    return r.returncode, text, log.read_text(encoding="utf-8").splitlines()


def _m2_tree(tmp_path, mode):
    """A layered TIFF (B), a two-page layered TIFF (B, V15), a TIFF with DNG
    private data (A) and a perfect one, dated two hours back."""
    root, src, jf, args = M1._layout(tmp_path, mode)
    files = {"B": M1._layered(src / NAME), "B2": M1._layered(src / "m [2].tif", 4, pages=2),
             "A": M1._tiff(src / "dng [1].tif", 3, M1._DNG), "P": M1._tiff(src / M1.PERFECT, 2)}
    for f in src.iterdir():
        M1._shift(f, -7200)
    return root, src, jf, args, files


@needs_tools
@pytest.mark.parametrize("mode", ["m6", "m7-sub"])
def test_m2_a_moving_run_checks_the_pixels_of_each_photo_it_moves(tmp_path, mode):
    """m2: every page's JXL of a photo whose source a moving run may release
    is decoded and compared before the source goes (and they all pass: the
    sources move); a deleting run without the option decodes only the
    perfect photo's, as before."""
    root, src, jf, args, files = _m2_tree(tmp_path / "copy", mode)
    rc, text, decoded = _decode_run(tmp_path / "copy", [*args, "--on-imperfect", "all",
                                                        "--sync", *DEL])
    assert rc == 0, text[-3000:]
    assert sorted(decoded) == ["p [1].jxl"], decoded
    root, src, jf, args, files = _m2_tree(tmp_path / "move", mode)
    md5s = {k: _md5(f) for k, f in files.items()}
    rc, text, decoded = _decode_run(tmp_path / "move", [*args, "--on-imperfect", "all",
                                                        "--sync", *DEL, *MOVE])
    assert rc == 0, text[-3000:]
    assert sorted(decoded) == sorted(["a [1] 50%off.jxl", "m [2].jxl", "m [2]_page1.jxl",
                                      "dng [1].jxl", "p [1].jxl"]), decoded
    for k in ("B", "B2", "A"):
        assert not files[k].exists(), (k, text[-3000:])
        assert _md5(jf / files[k].name) == md5s[k]
    assert not files["P"].exists() and not (jf / files["P"].name).exists()


@needs_tools
@pytest.mark.parametrize("mode", ["m6", "m7-sub"])
def test_m2_a_jxl_that_fails_its_pixel_check_keeps_the_source(tmp_path, mode):
    """m2: the layered photo's JXL decodes to other pixels: the run's error
    (#701: set aside as <name>_jxlphoto-error.jxl, never under its final
    name), the source stays, its original is copied (class D is sent by
    `complete`), and the next run makes the JXL again and moves it."""
    root, src, jf, args, files = _m2_tree(tmp_path, mode)
    s = files["B"]
    s_md5 = _md5(s)
    jxl = jf / Path(NAME).with_suffix(".jxl")
    rc, text, decoded = _decode_run(tmp_path, [*args, *CMP, "--sync", *DEL, *MOVE],
                                    spoil="a [1]")
    assert rc == 1, text[-3000:]
    assert s.is_file() and _md5(s) == s_md5
    assert not jxl.exists() and (jf / "a [1] 50%off_jxlphoto-error.jxl").is_file()
    assert (jf / NAME).is_file() and _md5(jf / NAME) == s_md5
    assert "ORIGINAL COPIED, SOURCE KEPT | " + NAME in text, text[-3000:]
    assert "round-trip verification FAILED on page 0" in text
    assert not files["B2"].exists() and not files["P"].exists()      # the others moved
    rc, text, decoded = _decode_run(tmp_path, [*args, *CMP, "--sync", *DEL, *MOVE,
                                               "--delete-skipped"])
    assert rc == 0, text[-3000:]
    assert not s.exists() and jxl.is_file() and _md5(jf / NAME) == s_md5


@needs_tools
def test_m2_a_skipped_jxl_that_fails_or_a_check_that_cannot_run_keeps_the_source(tmp_path):
    """m2 neighbours: state 1 (the copy there, the JXL up to date) with
    --delete-skipped -- the skipped JXL decodes to other pixels: kept, the
    JXL is not this run's and stays as it is; a decode that cannot run
    (djxl fails): kept, no JXL set aside. Never a run error for a page this
    run did not write."""
    root, src, jf, args, files = _m2_tree(tmp_path, "m6")
    s = files["B"]
    s_md5 = _md5(s)
    jxl = jf / Path(NAME).with_suffix(".jxl")
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP)
    assert rc == 0 and (jf / NAME).is_file(), out[-3000:]
    j_md5 = _md5(jxl)
    for how in ("", "raise"):
        rc, text, decoded = _decode_run(tmp_path, [*args, *CMP, "--sync", *DEL, *MOVE,
                                                   "--delete-skipped"], spoil="a [1]", how=how)
        assert rc == 0, text[-3000:]
        assert s.is_file() and _md5(s) == s_md5 and _md5(jxl) == j_md5, how
        assert "ORIGINAL COPIED, SOURCE KEPT | " + NAME in text and "pixel check" in text
        assert not list(jf.glob("*_jxlphoto-error.jxl"))


@needs_tools
def test_m2_a_perfect_photo_whose_check_fails_is_copied_never_moved(tmp_path):
    """m2 neighbour (class D alone): a perfect TIFF whose fresh JXL fails the
    gate's own pixel check is the run's error and its original is sent
    (`complete` sends class D) -- in a moving run its source stays: the next
    run tries again where the photo is. dev6 deleted it."""
    root, src, jf, args, files = _m2_tree(tmp_path, "m7-sub")
    p = files["P"]
    p_md5 = _md5(p)
    rc, text, decoded = _decode_run(tmp_path, [*args, *CMP, "--sync", *DEL, *MOVE],
                                    spoil="p [1]")
    assert rc == 1, text[-3000:]
    assert p.is_file() and _md5(p) == p_md5
    assert (jf / p.name).is_file() and _md5(jf / p.name) == p_md5
    assert "ORIGINAL COPIED, SOURCE KEPT | " + p.name in text, text[-3000:]


# ------------------------------------------------------------------- m3
# m3: a temp a kill left during the copy (K1-K3) is swept after the same
# one-hour rule once the source has moved too: the encoder sweeps the
# leftover temps of the originals recorded in the folders it writes into
# or leaves a recorded copy out of. dev6 left it for good (the photo's
# output is no longer planned once its source is gone).
def _age(path, secs):
    """Set every date of `path` (creation too, on Windows) `secs` back."""
    t = time.time() - secs
    os.utime(path, (t, t))
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                    ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
                                    wintypes.HANDLE]
        h = k32.CreateFileW(str(path), 0x100, 7, None, 3, 0x80, None)   # FILE_WRITE_ATTRIBUTES
        assert h not in (None, ctypes.c_void_p(-1).value)
        ft = int((t + 11644473600) * 10_000_000)
        val = wintypes.FILETIME(ft & 0xFFFFFFFF, ft >> 32)
        try:
            assert k32.SetFileTime(h, ctypes.byref(val), ctypes.byref(val), ctypes.byref(val))
        finally:
            k32.CloseHandle(h)


_TMP_OLD = "0123456789abcdef0123456789abcdef_a [1] 50%off.tmp"
_TMP_YOUNG = "fedcba9876543210fedcba9876543210_a [1] 50%off.tmp"


@needs_tools
@pytest.mark.parametrize("mode", ["m6", "m7-sub"])
def test_m3_an_old_temp_of_a_moved_original_is_swept(tmp_path, mode):
    """m3: after the move, a temp of the moved original older than an hour
    (by its newest date) is removed by a later run that writes into that
    folder (m7-sub: another photo of TIFF16) or leaves the copy out (m6); a
    younger one stays, said once. The copy, its line and the JXL stay."""
    root, src, jf, args = M1._layout(tmp_path, mode)
    s = M1._layered(src / NAME)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, "--sync", *DEL, *MOVE)
    assert rc == 0 and not s.exists(), out[-3000:]
    old, young = jf / _TMP_OLD, jf / _TMP_YOUNG
    old.write_bytes(b"x" * 777)
    young.write_bytes(b"y" * 777)
    _age(old, 7200)
    if mode == "m7-sub":
        M1._tiff(src / "new.tif", 5)          # a later photo: this run plans into 16B_JXL
    keep = {p.name: _md5(p) for p in jf.iterdir()
            if p.suffix != ".tmp" and p.name != "jxlphoto_not_perfect.txt"}
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, "--sync")
    assert rc == 0, out[-3000:]
    assert not old.exists() and young.exists(), out[-3000:]
    assert "Removed a leftover temp from an interrupted run" in out
    assert "younger than" in out
    for name, md5 in keep.items():
        assert _md5(jf / name) == md5, name


@needs_tools
def test_m3_a_folder_no_run_writes_into_keeps_its_temp(tmp_path):
    """m3, the limit the guide names: in mode 7 with its subfolder, once
    TIFF16 is empty no run looks at 16B_JXL again, so a leftover temp of a
    moved original stays there until a run writes into that folder (or it is
    deleted by hand). It is never a photo: its name ends in .tmp."""
    root, src, jf, args = M1._layout(tmp_path, "m7-sub")
    s = M1._layered(src / NAME)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, "--sync", *DEL, *MOVE)
    assert rc == 0 and not s.exists(), out[-3000:]
    old = jf / _TMP_OLD
    old.write_bytes(b"x" * 777)
    _age(old, 7200)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, "--sync")
    assert rc == 0 and old.exists(), out[-3000:]
    M1._tiff(src / "new.tif", 5)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, "--sync")
    assert rc == 0 and not old.exists(), out[-3000:]


@needs_tools
@windows
@pytest.mark.parametrize("where", ["K1", "K3"])
def test_m3_a_real_kill_during_the_copy_then_the_move_then_the_sweep(tmp_path, where):
    """m3 with a real kill (taskkill /F /T) during the copy (K1) or before
    the copy takes its name (K3); a moving run right away (the temp is too
    young to go); the temp's dates two hours back; a plain run removes it,
    and nothing else changes. Never zero copies."""
    root, src, jf, args, s, d = M1._m6(tmp_path)
    s_md5 = _md5(s)
    M1._planted(tmp_path, where, [*args, *CMP, "--sync", *DEL, *MOVE], kill=True)
    temps = list(jf.glob("*.tmp"))
    assert len(temps) == 1, temps
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, "--sync", *DEL, *MOVE,
                   "--delete-skipped")
    assert rc == 0 and not s.exists() and _md5(d) == s_md5, out[-3000:]
    assert temps[0].exists()
    _age(temps[0], 7200)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, "--sync")
    assert rc == 0, out[-3000:]
    assert not temps[0].exists(), out[-3000:]
    assert _md5(d) == s_md5 and NAME in M1._ledger_names(jf)


# ------------------------------------------------------------------- m4
# m4: the words. The end-of-run block files a moved photo under its own
# meaning (never "the source is kept"); the summary says the moved sources
# next to "Sources DELETED"; the gate's KEEP line of a photo it marked for
# the move is INFO (the WARNING of a source that stays is the release's),
# so a re-export after a move warns once per run in the owner's layout.
def _warnings_naming(out, name):
    """The WARNING lines that name `name`, the end block's list lines aside."""
    return [ln for ln in out.splitlines()
            if "| WARNING |" in ln and name in ln and "    -> " not in ln]


@needs_tools
def test_m4_the_end_block_and_the_summary_say_what_moved(tmp_path):
    root, src, jf, args = M1._layout(tmp_path, "m7-sub")
    M1._layered(src / NAME)
    M1._cmyk(src / "c [1].tif")
    M1._tiff(src / M1.PERFECT, 2)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, "--sync", *DEL, *MOVE)
    assert rc == 1, out[-3000:]                       # the CMYK's own error
    assert ("picture content left out, original moved (1): the output is written, but part "
            "of the picture is not in it; its original was moved into its JXL's folder "
            "(copied, checked, then the source deleted)") in out, out[-3000:]
    assert ("not supported, original moved (1): not converted: this kind of file is not "
            "supported; its original was moved into its JXL's folder") in out
    assert "picture content left out (1)" not in out and "not supported (1)" not in out
    assert "the sources moved with their original are counted below (Sources MOVED)" in out
    assert "Sources DELETED: 1 " in out
    assert "Sources MOVED: 2 (each original copied into its JXL's folder, checked" in out
    # Each moved photo: no WARNING naming it (the moves are INFO).
    assert not _warnings_naming(out, NAME), _warnings_naming(out, NAME)
    assert "KEEP source until its original is moved (Photoshop layers" in out


@needs_tools
def test_m4_without_the_option_the_words_are_those_of_before(tmp_path):
    root, src, jf, args = M1._layout(tmp_path, "m7-sub")
    M1._layered(src / NAME)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, "--sync", *DEL)
    assert rc == 0, out[-3000:]
    assert "| WARNING |   KEEP source (Photoshop layers (TIFF tag 37724), which its JXL" in out
    assert ("picture content left out (1): the output is written, but part of the picture is "
            "not in it; the source is kept") in out
    assert "Sources MOVED" not in out and "original moved" not in out
    assert "counted below" not in out


@needs_tools
@pytest.mark.parametrize("mode", ["m7-sub", "m6"])
def test_m4_a_re_export_after_a_move_warns_once_per_run(tmp_path, mode):
    """m4 (plan H1): the photo moved, then exported again with other bytes:
    a moving run remakes its JXL, keeps the new TIFF (an older original is
    already there) and says so with ONE warning naming it; in mode 6 the
    copy's own "Left out" line (round 127R, a WARNING in a layout that
    searches the JXL folder) is the second, as the plan's table says."""
    root, src, jf, args = M1._layout(tmp_path, mode)
    s = M1._layered(src / NAME, 1)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, "--sync", *DEL, *MOVE)
    assert rc == 0 and not s.exists(), out[-3000:]
    M1._layered(src / NAME, 5)
    M1._shift(src / NAME, 10)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, "--sync", *DEL, *MOVE,
                   "--delete-skipped")
    assert rc == 0 and s.is_file(), out[-3000:]
    w = _warnings_naming(out, NAME)
    assert any("ORIGINAL NOT SENT" in ln and "an older original is already there" in ln
               for ln in w), w
    others = [ln for ln in w if "ORIGINAL NOT SENT" not in ln]
    if mode == "m7-sub":
        assert not others, others
    else:
        assert len(others) == 1 and "Left out:" in others[0], others


def test_m4_the_wizards_summary_counts_the_moved_sources(tmp_path, monkeypatch):
    """m4 in the wizard's summary: SOURCES MOVED next to SOURCES DELETED, the
    kept count says how many of them then moved, the originals line counts
    them, and a moved photo is filed under its own meaning."""
    import json
    import test_crossfix_r127_send_original as R127
    wp, menu = R127._menu(tmp_path, monkeypatch)
    line = "##JXLSUM## " + json.dumps({
        "ok": 3, "errors": 0, "log": "",
        "extras": {wp._common.SUMMARY_DELETED: 1, wp._common.SUMMARY_KEPT: 2},
        "failures": [], "originals_copied": 2, "originals_there": 0,
        "originals_not_sent": 0, "originals_removed": 0, "originals_moved": 2,
        "not_perfect": [{"file": f"D:\\x\\{NAME}", "class": "picture_left_out",
                         "reason": "Photoshop layers", "output": "a.jxl",
                         "action": "original moved to D:\\x\\16B_JXL (copied, checked, then "
                                   "the source deleted)"}]})
    s = menu._parse_child_summary(line)
    rep = {"index": 1, "mode": 7, "source": "x", "state": "ok", "summary": s, "deletes": True}
    extras = dict(s["extras"])
    lines = menu._build_manifest_summary_lines([rep], {"ok": 3, "overwritten": 0,
                                                       "skipped": 0, "unreadable": 0,
                                                       "errors": 0}, extras, [], [], [], 1, 0,
                                               0, False, False)
    text = "\n".join(t for t, _s in lines)
    assert "SOURCES DELETED: 1" in text
    assert "SOURCES MOVED: 2 (each original copied into its JXL's folder" in text
    assert "Sources KEPT by a delete gate: 2 (each one named below; 2 of them then moved)" in text
    assert "2 copied, 2 moved (their source deleted)" in text
    assert "picture content left out, original moved (1): " in text
    assert "the source is kept" not in text


# ============================================================ part B: M2
# The wizard asks it (the move plan's section 5): on the review's "Imperfect
# photos" row, only with [D] and only in a TIFF job, a second question [c]
# copy (the default) / [m] move; the time screen and the summary say it; the
# preset key advanced.move_originals (an old preset without it copies, a
# preset that deletes stays refused on its own); --move-originals goes to
# the encoder next to --delete-source, never without it.
def _wizard(tmp_path, monkeypatch):
    import test_crossfix_r127_send_original as R127
    wp, menu = R127._menu(tmp_path, monkeypatch)
    return wp, menu, R127._wf


def _argv(wp, menu, wf, mode=None, manifest=False):
    mode = wf["mode"] if mode is None else mode
    origin, dest = wf["origin_format"], wf["dest_format"]
    script = "jxl_tiff_encoder.py" if origin == "tiff" else "jxl_jpeg_transcoder.py"
    return menu.build_child_cmd(script, origin, dest, str(tmp_dir_of(wf)), None, mode, 2, wf,
                                wf["advanced_options"], manifest=manifest, quiet=True)


def tmp_dir_of(wf):
    return Path(wf["input_dir"])


def test_b_the_review_asks_copy_or_move_only_with_d_in_a_tiff_job(tmp_path, monkeypatch):
    wp, menu, _wf = _wizard(tmp_path, monkeypatch)

    def edit(wf, delete_on, answers):
        menu._ui = wp.ScriptedUI(answers)
        menu._imperfect_row(wf, delete_on)[3]()
        return menu._ui.asked

    # [D] in a TIFF job, complete: the second question; [m] moves.
    wf = _wf(adv={"delete_source": True})
    assert menu._imperfect_row(wf, True)[2] == "list them only"
    asked = edit(wf, True, {"review.imperfect": ["2"], "review.imperfect_move": ["m"]})
    assert asked == ["review.imperfect", "review.imperfect_move"]
    assert wf["advanced_options"]["move_originals"] is True
    assert wf["advanced_options"]["on_imperfect"] == "complete"
    assert "MOVED" in menu._imperfect_row(wf, True)[2]
    # Enter on the second question: its default is the answer before ([m]);
    # a fresh one defaults to [c].
    edit(wf, True, {"review.imperfect": ["3"], "review.imperfect_move": [None]})
    assert wf["advanced_options"]["move_originals"] is True
    edit(wf, True, {"review.imperfect": ["3"], "review.imperfect_move": ["c"]})
    assert "move_originals" not in wf["advanced_options"]
    assert "copied" in menu._imperfect_row(wf, True)[2]
    w2 = _wf(adv={"delete_source": True})
    edit(w2, True, {"review.imperfect": ["2"], "review.imperfect_move": [None]})
    assert "move_originals" not in w2["advanced_options"]
    # [m] again, then 'list them only': no move is kept.
    edit(wf, True, {"review.imperfect": ["2"], "review.imperfect_move": ["m"]})
    assert edit(wf, True, {"review.imperfect": ["1"]}) == ["review.imperfect"]
    assert "move_originals" not in wf["advanced_options"]
    assert "on_imperfect" not in wf["advanced_options"]
    # Without [D], and in a JPEG job with [D]: never asked (ScriptedUI raises
    # on a question it has no answer for).
    for w, delete_on in ((_wf(), False),
                         (_wf("jpeg", adv={"delete_source": True}, conv="convert_lossy"), True)):
        assert edit(w, delete_on, {"review.imperfect": ["2"]}) == ["review.imperfect"]
        assert "move_originals" not in w["advanced_options"]
    # Fixed rows (in place, modes 3/4): nothing to ask.
    for mode in (8, 3, 4):
        assert menu._imperfect_row(_wf(mode=mode, adv={"delete_source": True}), True)[3] is None
    # A move answered, then [D] turned off: the row says copied, the run copies.
    w3 = _wf(adv={"on_imperfect": "complete", "move_originals": True})
    assert "copied" in menu._imperfect_row(w3, False)[2]


def test_b_the_encoder_gets_move_only_with_its_delete_and_a_choice_that_sends(tmp_path,
                                                                            monkeypatch):
    wp, menu, _wf = _wizard(tmp_path, monkeypatch)
    full = {"delete_source": True, "on_imperfect": "complete", "move_originals": True}
    argv = _argv(wp, menu, _wf(adv=full))
    assert "--move-originals" in argv and "--delete-source" in argv
    assert argv.index("--move-originals") > argv.index("--delete-source")
    assert argv[argv.index("--on-imperfect") + 1] == "complete"
    # Each missing piece: no --move-originals (the encoder would exit 2).
    for drop in ("delete_source", "on_imperfect", "move_originals"):
        adv = {k: v for k, v in full.items() if k != drop}
        assert "--move-originals" not in _argv(wp, menu, _wf(adv=adv)), drop
    assert "--move-originals" not in _argv(wp, menu, _wf(adv={**full, "on_imperfect": "list"}))
    for mode in (3, 4, 8):
        a = _argv(wp, menu, _wf(mode=mode, adv=full))
        assert "--move-originals" not in a and "--on-imperfect" not in a, mode
    a = _argv(wp, menu, _wf(mode=0, adv=full))
    assert "--move-originals" not in a
    w = _wf(mode=0, adv=full)
    w["mode_config"] = {"output_dir": str(tmp_path / "out")}
    assert "--move-originals" in _argv(wp, menu, w)
    # A JPEG job never gets it, whatever its options say.
    jw = _wf("jpeg", adv=full, conv="convert_lossy")
    assert "--move-originals" not in _argv(wp, menu, jw)
    # The delete typed in the expert flags carries it too (the screens say MOVED).
    fw = _wf(adv={"on_imperfect": "all", "move_originals": True})
    fw["expert_flags"] = "--delete-source"
    assert "--move-originals" in _argv(wp, menu, fw)
    # The child takes the argv: the encoder's own parser and refusals.
    enc = M1._load("jxl_tiff_encoder")
    argv = _argv(wp, menu, _wf(adv=full))
    ns = enc.build_parser().parse_args(argv[2:])
    assert ns.move_originals and ns.delete_source and ns.on_imperfect == "complete"


def test_b_the_expert_flags_point_to_the_question(tmp_path, monkeypatch):
    wp, menu, _wf = _wizard(tmp_path, monkeypatch)
    why = wp._expert_flags_problem("tiff", "jxl", "--delete-source --move-originals")
    assert why and "Imperfect photos" in why and "[m]" in why, why
    assert wp._expert_flags_problem("tiff", "jxl", "--sync") is None


def test_b_the_time_screen_and_the_summary_say_moved(tmp_path, monkeypatch):
    wp, menu, _wf = _wizard(tmp_path, monkeypatch)
    full = {"delete_source": True, "on_imperfect": "all", "move_originals": True}
    text = wp._hhmm_delete_text(_wf(adv=full))
    assert "ORIGINALS of the imperfect photos will be MOVED into their JXL's folder" in text
    for adv in ({"delete_source": True, "on_imperfect": "all"},
                {**full, "on_imperfect": "list"}):
        assert "MOVED" not in wp._hhmm_delete_text(_wf(adv=adv))
    assert "MOVED" not in wp._hhmm_delete_text(_wf(mode=3, adv=full))
    mf = _wf(mode=99, adv=full)
    assert "MOVED" in wp._hhmm_delete_text(mf) and "manifest row" in wp._hhmm_delete_text(mf)
    monkeypatch.setattr(menu, "_count_origin_files", lambda wf, mode: 3)
    info = menu._summary_info(_wf(adv=full))
    assert any("ORIGINALS are MOVED" in i for i in info), info
    info = menu._summary_info(_wf(adv={"delete_source": True, "on_imperfect": "all"}))
    assert not any("MOVED" in i for i in info), info


def test_b_the_preset_key_and_old_presets(tmp_path, monkeypatch):
    """advanced.move_originals rides in a preset (the job and its v1 copy);
    an old preset without the key copies; a preset with the key and no delete
    copies (the key alone moves nothing)."""
    wp, menu, _wf = _wizard(tmp_path, monkeypatch)
    adv = {"delete_source": True, "on_imperfect": "complete", "move_originals": True}
    session = {"last_origin_format": "tiff", "last_dest_format": "jxl",
               "last_conversion_type": "jxl_tiff_encoder", "last_output_mode": "7",
               "last_input_dir": str(tmp_path), "last_advanced_options": dict(adv)}
    back = wp._preset_session(wp._preset_v2(session))
    assert back["last_advanced_options"]["move_originals"] is True
    old = dict(session, last_advanced_options={"delete_source": True,
                                               "on_imperfect": "complete"})
    back = wp._preset_session(wp._preset_v2(old))
    assert "move_originals" not in back["last_advanced_options"]
    w = _wf(adv=back["last_advanced_options"])
    assert "--move-originals" not in _argv(wp, menu, w)
    w = _wf(adv={"on_imperfect": "complete", "move_originals": True})
    assert "--move-originals" not in _argv(wp, menu, w)


def test_b_a_preset_that_moves_is_refused_unattended(tmp_path):
    """A preset that deletes (and so may move) stays refused by --run-preset,
    exit 2, before anything starts; its --dry-run simulates the move."""
    import json
    tree = tmp_path / "t"
    root, src, jf, args = M1._layout(tree, "m7-sub")
    s = M1._layered(src / NAME)
    preset = {"last_origin_format": "tiff", "last_dest_format": "jxl",
              "last_conversion_type": "jxl_tiff_encoder", "last_output_mode": "7",
              "last_input_dir": str(root),
              "last_mode_config": {"export_subfolder": "TIFF16"},
              "last_advanced_options": {"delete_source": True, "on_imperfect": "complete",
                                        "move_originals": True, "sync": True}}
    home = tmp_path / "home"
    home.mkdir()
    (home / ".jxl_tools_config.json").write_text(
        json.dumps({"presets": {"mv": preset}, "dependencies_checked": False}), encoding="utf-8")
    env = _env(tmp_path, USERPROFILE=str(home), HOME=str(home))
    r = subprocess.run([sys.executable, str(SCRIPTS / "jxl_photo.py"), "--run-preset", "mv"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=600, env=env, stdin=subprocess.DEVNULL, cwd=str(tmp_path))
    out = r.stdout + r.stderr
    assert "Traceback (most recent call last)" not in out, out[-3000:]
    assert r.returncode == 2, out[-3000:]
    assert "deletes source files" in out, out[-3000:]
    assert s.is_file() and not jf.exists()


def test_b_a_folder_list_moves_in_the_rows_that_can_send(tmp_path, monkeypatch):
    """A manifest is asked once (one review, one HHMM); each row's command
    gets --move-originals only where it sends: a mode-7 row does, a mode-3,
    mode-4 or mode-8 row neither sends nor moves."""
    wp, menu, _wf = _wizard(tmp_path, monkeypatch)
    full = {"delete_source": True, "on_imperfect": "complete", "move_originals": True}
    mf = _wf(mode=99, adv=full)
    for mode, want in ((7, True), (6, True), (2, True), (3, False), (4, False), (8, False)):
        a = _argv(wp, menu, mf, mode=mode, manifest=True)
        assert ("--move-originals" in a) is want, (mode, a)
        assert ("--on-imperfect" in a) is want, (mode, a)
        assert "--delete-source" in a


def test_b_without_the_answer_the_argv_is_that_of_before(tmp_path, monkeypatch):
    """The wizard's argv of a job that never answered [m] (or answered [c])
    is the argv of before, flag for flag (the goldens do not change)."""
    wp, menu, _wf = _wizard(tmp_path, monkeypatch)
    for adv in ({}, {"delete_source": True}, {"on_imperfect": "complete"},
                {"delete_source": True, "on_imperfect": "all", "delete_skipped": True}):
        base = _argv(wp, menu, _wf(adv=adv))
        assert "--move-originals" not in base
        assert _argv(wp, menu, _wf(adv={**adv, "move_originals": False})) == base

"""An event got another name after "Free up space" took its originals away (3.0.0-beta2).

The JXLs are the only copies of these photos, and the journal says so by the PLACE each
original left. Under the new name, with originals that came back from another disk, and
with that name written down (--restamp-moved), nothing tied the JXL to that place any
more: the next sync wrote it over, exit 0. So the journal is asked by the bytes too, and
the rows of test_v300_set_aside_new_scan.py have to come out as if the event had never
been renamed.
"""
import os
import shutil
import sys
import threading
import time

import pytest

pytest.importorskip("tifffile")
if os.name != "nt":
    pytest.skip("needs subst", allow_module_level=True)

from _r130_helpers import HOSTILE, OLD, dry_then_real, needs_tools, run, write_tiff  # noqa: E402
from gui_aside_helper import Drive  # noqa: E402
from test_v300_set_aside_new_scan import (ENC, HERE, JOURNAL, ROWS, G, asked, base, com, disk,  # noqa: E402,F401
                                          journal, jxls, library, outcome, put, scan, went)

NEW = "Scans, 旅 [2] 5%"
LEFT = {n: r[3] for n, r in ROWS.items()}


def renamed(tmp, d, how, disk_, to=None, press=True):  # noqa: F811
    """The originals leave; the event gets another name (or place), and the same originals come back from another disk."""
    safe = tmp / "another disk"
    shutil.copytree(d, safe, ignore=shutil.ignore_patterns("*.jxl"))
    env = went(tmp, disk_, d, how)
    new = to or d.with_name(NEW)
    if to:
        shutil.copytree(d, new)
        shutil.rmtree(d)
    else:
        os.rename(d, new)
    shutil.copytree(safe, new, dirs_exist_ok=True)
    if press:
        rc, out = run(tmp, ENC, new, *HERE, "--restamp-moved")
        assert rc == 0 and f"Restamp: {len(list(new.glob('*.jxl')))} rewritten" in out, out[-3000:]
    return new, env


@needs_tools
@pytest.mark.parametrize("how", ["deleted", "set aside", "receipt", "damaged"])
def test_the_rows_come_out_as_if_it_had_kept_its_name(tmp_path, disk, monkeypatch, how):  # noqa: F811
    d, env = renamed(tmp_path, library(tmp_path, disk), how, disk)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    before = jxls(d)
    put(d, 1)
    rc, out = dry_then_real(tmp_path, ENC, d, *HERE, "--sync")
    assert outcome(before, jxls(d), out) == LEFT, out[-6000:]
    assert rc == 1 and ("cannot be read" if how == "damaged" else "set aside or deleted since") in out


@needs_tools
@pytest.mark.parametrize("more", [("--sync",), ("--sync", "--no-overwrite-guard"), ("--overwrite", "--no-overwrite-guard"), ("--restamp-then-sync",)], ids=" ".join)
@pytest.mark.parametrize("press", [True, False], ids=["pressed", "not pressed"])
def test_whatever_the_run_says(tmp_path, disk, press, more):  # noqa: F811
    """With the guard off (the owner's presets) it was written over without the press as well."""
    few = ("0001", "0003")
    d, _ = renamed(tmp_path, library(tmp_path, disk, few), "deleted", disk, press=press)
    before = jxls(d)
    put(d, 1, few)
    rc, out = run(tmp_path, ENC, d, *HERE, *more)
    assert rc == 1 and jxls(d) == before, out[-3000:]


@needs_tools
@pytest.mark.parametrize("press", [True, False], ids=["pressed", "not pressed"])
def test_a_damaged_journal_with_the_guard_off(tmp_path, disk, press):  # noqa: F811
    """Whose original left cannot be read: it is asked for a proof, never taken for "nothing left"."""
    few = ("0001", "0010")
    d, _ = renamed(tmp_path, library(tmp_path, disk, few), "damaged", disk, press=press)
    before = jxls(d)
    put(d, 1, few)
    rc, out = run(tmp_path, ENC, d, *HERE, "--sync", "--no-overwrite-guard")
    now = jxls(d)
    assert rc == 1 and now["0001.jxl"] == before["0001.jxl"] and now["0010.jxl"] != before["0010.jxl"], out[-3000:]


@needs_tools
def test_renamed_twice_and_taken_to_another_disk(tmp_path, disk, monkeypatch):  # noqa: F811
    """The journal does not lie above it there: the window's copy of it is asked by the bytes."""
    few = ("0001", "0002", "0003", "0010")
    d, _ = renamed(tmp_path, library(tmp_path, disk, few), "deleted", disk)
    os.rename(d, d.with_name("third"))
    d = d.with_name("third")
    other = Drive(tmp_path / "other")
    try:
        to = other.top / HOSTILE / "fourth"
        shutil.copytree(d, to)
        shutil.rmtree(d)
        folder = next((disk.top / "jxl-photo set aside").glob("2*"))
        (tmp_path / "kept").mkdir()
        shutil.copyfile(folder / JOURNAL, tmp_path / "kept" / "receipt-7.jsonl")
        monkeypatch.setenv("JXLPHOTO_ASIDE_RECEIPTS", str(tmp_path / "kept"))
        rc, out = run(tmp_path, ENC, to, *HERE, "--restamp-moved")
        assert rc == 0 and "4 rewritten" in out
        before = jxls(to)
        put(to, 1, few)
        rc, out = run(tmp_path, ENC, to, *HERE, "--sync", "--summary-json")
        assert {n: before[f"{n}.jxl"] == jxls(to)[f"{n}.jxl"] for n in few} == {"0001": True, "0002": True, "0003": True, "0010": False} and rc == 1, out[-3000:]
    finally:
        other.away()


@needs_tools
def test_untouched_nothing_is_read_or_named(tmp_path, disk):  # noqa: F811
    """The originals that came back, as they were: up to date, no picture is compared."""
    d, _ = renamed(tmp_path, library(tmp_path, disk, ("0001", "0003")), "deleted", disk)
    before = jxls(d)
    rc, out = run(tmp_path, ENC, d, *HERE, "--sync")
    assert rc == 0 and jxls(d) == before and "comparing the pictures" not in out


@needs_tools
def test_another_photo_of_that_run_goes_on(tmp_path, disk):  # noqa: F811
    """Only the bytes that left are asked for: a neighbour that never left is edited and archived as ever."""
    d = library(tmp_path, disk, ("0001",))
    d, _ = renamed(tmp_path, d, "deleted", disk)
    write_tiff(d / "mine.tif", 5, date=OLD)
    assert run(tmp_path, ENC, d, *HERE, "--sync")[0] == 0
    before = jxls(d)
    write_tiff(d / "mine.tif", 6, date=60)
    rc, out = run(tmp_path, ENC, d, *HERE, "--sync")
    assert rc == 0 and jxls(d)["mine.jxl"] != before["mine.jxl"] and jxls(d)["0001.jxl"] == before["0001.jxl"], out[-3000:]


# --- the question itself -------------------------------------------------------------------

SUM = com.hashlib.sha256(bytes.fromhex("ab" * 32)).hexdigest()[:16]


def test_asked_by_the_bytes(base):  # noqa: F811
    old, now = scan(base), scan(base, "elsewhere.tif")
    journal(base, [old], ("going", "done"))
    assert asked([now], sums=(SUM,)) == (["bytes"], []) == asked([now], True, sums=(SUM,))
    assert asked([now], sums=("0" * 16,)) == ([""], []) == asked([now])
    assert asked([old], sums=(SUM,)) == (["left"], [])
    # Put back: it did not leave.
    journal(base, [old], ("going", "done", "back"))
    assert asked([now], sums=(SUM,)) == ([""], [])


def test_the_very_file_that_left_is_no_new_scan(base):  # noqa: F811
    old, now = scan(base), scan(base, "elsewhere.tif")
    st = os.stat(now)
    journal(base, [old], ("going", "done"), size=st.st_size, mtime_ns=st.st_mtime_ns)
    assert asked([now], True, sums=(SUM,)) == ([""], []) and asked([now], False, sums=(SUM,)) == (["bytes"], [])


def test_a_line_without_bytes_is_one_that_cannot_be_read(base):  # noqa: F811
    """By its place alone nobody finds it again after a rename: so every one is asked."""
    old, now = scan(base), scan(base, "elsewhere.tif")
    journal(base, [old], ("going", "done"), sha256=None)
    said, log = asked([old, now], sums=(SUM,))
    assert said == ["left", "unread"] and len(log) == 1 and "cannot be told whole" in log[0]


def test_a_copy_of_a_journal_of_another_place(base, tmp_path, monkeypatch):  # noqa: F811
    """Its disk is away: the copy tells it. The disk is there and says "put back": that holds, not the copy."""
    now, far = scan(base), tmp_path / "far"
    (far / "x").mkdir(parents=True)
    j = journal(far, [far / "x" / "a.tif"], ("going", "done"))
    (tmp_path / "kept").mkdir()
    shutil.copyfile(j, tmp_path / "kept" / "receipt-1.jsonl")
    monkeypatch.setenv("JXLPHOTO_ASIDE_RECEIPTS", str(tmp_path / "kept"))
    assert asked([now], sums=(SUM,)) == (["bytes"], [])
    journal(far, [far / "x" / "a.tif"], ("going", "done", "back"))
    assert asked([now], sums=(SUM,)) == ([""], [])
    shutil.rmtree(far)
    assert asked([now], sums=(SUM,)) == (["bytes"], [])
    assert G is not None


def cut(j):
    """Its first line stays whole; of the others only halves are left."""
    first, *more = j.read_text("utf-8").splitlines()
    j.write_text("\n".join([first, *(x[:len(x) // 2] for x in more)]) + "\n", "utf-8")


def asked_of(tiff, jxl):
    """What is said of one TIFF, and of the JXL its record names: `asked` knows only the TIFF's place."""
    g = G()
    ask = com._aside_left(g, [str(tiff)], [str(jxl)])
    return ask(tiff, False, com._JxlSays(None, (), None, None, (SUM,))), g.logger.said


def test_a_journal_that_cannot_be_read_where_only_the_jxls_lie(base, tmp_path):  # noqa: F811
    """The TIFFs came to another disk: no journal lies above them, and the one above the JXLs is cut."""
    now = tmp_path / "far" / "a.tif"
    now.parent.mkdir()
    now.write_bytes(b"new")
    j = journal(base, [scan(base)], ("going", "done"))
    assert asked_of(now, base / "J" / "a.jxl") == ("bytes", [])
    cut(j)
    said, log = asked_of(now, base / "J" / "a.jxl")
    assert said == "unread" and len(log) == 1 and str(j) in log[0] and f"move {j.parent} to another place" in log[0]


def test_only_the_windows_copy_is_there_and_it_is_cut(base, tmp_path, monkeypatch):  # noqa: F811
    now, far, kept = scan(base), tmp_path / "far", tmp_path / "kept"
    (far / "x").mkdir(parents=True)
    kept.mkdir()
    j = journal(far, [far / "x" / "a.tif"], ("going", "done"))
    shutil.copyfile(j, kept / "receipt-1.jsonl")
    cut(kept / "receipt-1.jsonl")
    monkeypatch.setenv("JXLPHOTO_ASIDE_RECEIPTS", str(kept))
    assert asked([now], sums=(SUM,)) == (["bytes"], [])          # the journal itself tells all of it
    shutil.rmtree(far)
    said, log = asked([now], sums=(SUM,))
    assert said == ["unread"] and len(log) == 1
    assert f"move {kept / 'receipt-1.jsonl'} to another place or delete it" in log[0]      # which file, whole, and what comes of it


def test_a_disk_that_is_away_is_no_doubt_where_the_copy_is_whole(base, tmp_path, monkeypatch):  # noqa: F811
    """"Not ready" (a card reader without its card, a share that is off) is no journal that cannot be read."""
    now, far, kept = scan(base), tmp_path / "far", tmp_path / "kept"
    (far / "x").mkdir(parents=True)
    kept.mkdir()
    j = journal(far, [far / "x" / "a.tif"], ("going", "done"))
    shutil.copyfile(j, kept / "receipt-1.jsonl")
    monkeypatch.setenv("JXLPHOTO_ASIDE_RECEIPTS", str(kept))
    real, stat = os.scandir, os.stat

    def shut(what, away):
        def ask(p, *a, **k):
            if "far" in os.fspath(p).lower().split(os.sep) and away in os.fspath(p):
                raise PermissionError(13, "not ready", os.fspath(p), 21)
            return what(p, *a, **k)
        return ask
    with monkeypatch.context() as m:
        m.setattr(os, "scandir", shut(real, "far"))
        m.setattr(os, "stat", shut(stat, "far"))
        assert asked([now], sums=(SUM,)) == (["bytes"], []) and asked([now], sums=("0" * 16,)) == ([""], [])
    # The disk is there, and Windows does not let us look into the folder: that is a doubt.
    with monkeypatch.context() as m:
        m.setattr(os, "scandir", shut(real, "set aside"))
        assert asked([now], sums=("0" * 16,))[0] == ["unread"]


# --- a network drive that is off ---------------------------------------------------------------

OFF = "\\\\server that is off\\photos"


@pytest.fixture
def off(base, tmp_path, monkeypatch):  # noqa: F811
    """A whole copy of a journal names a share whose server does not answer. The list of what was asked there."""
    import jxl_photo as wp
    kept, asked_, free = tmp_path / "kept", [], threading.Event()
    j = journal(base, [scan(base)], ("going", "done"), start={"base": OFF, "volume": 5, "base_id": 5}, where=kept / "receipt-1.jsonl")
    monkeypatch.setenv("JXLPHOTO_ASIDE_RECEIPTS", str(kept))
    monkeypatch.delenv("JXLPHOTO_ASIDE_OFF", raising=False)
    for m in {com, wp._common}:
        monkeypatch.setattr(m, "_ASIDE_NET_WAIT", 0.3, raising=False)

    def waits(real):
        def ask(p, *a, **k):
            if "server that is off" in str(p):
                asked_.append(str(p))
                free.wait(6)
                raise FileNotFoundError(2, "off", str(p), 53)
            return real(p, *a, **k)
        return ask
    monkeypatch.setattr(os, "scandir", waits(os.scandir))
    monkeypatch.setattr(os, "stat", waits(os.stat))
    yield asked_, j
    free.set()


def test_a_share_that_is_off_is_not_waited_for(base, off):  # noqa: F811
    there, j = off
    now, t = scan(base, "elsewhere.tif"), time.monotonic()
    assert asked([now], sums=(SUM,)) == (["bytes"], [])          # its copy tells it all the same
    assert time.monotonic() - t < 5 and len(there) == 1
    cut(j)
    assert asked([now], sums=(SUM,))[0] == ["unread"]


def test_a_run_of_several_lines_asks_it_once(base, off, monkeypatch):  # noqa: F811
    import jxl_photo as wp
    there, _ = off
    menu, envs = wp.InteractiveMenu.__new__(wp.InteractiveMenu), []
    monkeypatch.setattr(wp.InteractiveMenu, "_stream_child", lambda self, cmd: envs.append(dict(self._child_env)) or 0)
    for _ in range(3):
        menu._run_subprocess(["x"])
    assert len(there) == 1 and envs == [{"JXLPHOTO_ASIDE_OFF": OFF, "JXLPHOTO_CUT_ELSEWHERE": ""}] * 3 and menu._child_env is None
    monkeypatch.setenv("JXLPHOTO_ASIDE_OFF", envs[0]["JXLPHOTO_ASIDE_OFF"])          # so it reaches the script
    assert asked([scan(base, "elsewhere.tif")], sums=(SUM,)) == (["bytes"], []) and len(there) == 1


def test_which_places_are_on_the_network(tmp_path):
    for p in ("\\\\nas\\photos", "\\\\?\\UNC\\nas\\photos\\x", "//nas/photos"):
        assert com._aside_on_network(p), p
    for p in (tmp_path, "\\\\?\\" + str(tmp_path)):
        assert not com._aside_on_network(p), p


@needs_tools
def test_the_words_reach_the_script(tmp_path, monkeypatch):
    import jxl_photo as wp
    menu = wp.InteractiveMenu.__new__(wp.InteractiveMenu)
    menu.config, menu._aside_off = None, OFF
    out = tmp_path / "said.txt"
    assert menu._run_subprocess([sys.executable, "-c", "import os, sys; open(sys.argv[1], 'w').write(os.environ.get('JXLPHOTO_ASIDE_OFF', ''))", str(out)]) == 0
    assert out.read_text() == OFF


# --- a run that nobody hands the window's copies ----------------------------------------------

def test_the_windows_own_folder_is_looked_into(base, tmp_path, monkeypatch):  # noqa: F811
    from gui import paths
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.delenv("JXLGUI_DATA", raising=False)
    now = scan(base, "elsewhere.tif")
    assert asked([now], sums=(SUM,)) == ([""], [])                # no window was ever here
    journal(base, [scan(base)], ("going", "done"), start={"base": "K:\\gone", "volume": 5, "base_id": 5}, where=paths.aside_dir() / "receipt-1.jsonl")
    assert asked([now], sums=(SUM,)) == (["bytes"], [])
    monkeypatch.setenv("JXLPHOTO_ASIDE_RECEIPTS", "")
    assert asked([now], sums=(SUM,)) == ([""], [])


@needs_tools
@pytest.mark.parametrize("press", [True, False], ids=["pressed", "not pressed"])
def test_an_event_on_another_disk_and_a_run_at_the_prompt(tmp_path, disk, press, monkeypatch):  # noqa: F811
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    few, other = ("0001", "0010"), Drive(tmp_path / "other")
    try:
        d, _ = renamed(tmp_path, library(tmp_path, disk, few), "deleted", disk, to=other.top / HOSTILE / "Scans", press=press)
        kept = tmp_path / "local" / "jxl-photo-gui" / "aside"
        kept.mkdir(parents=True)
        shutil.copyfile(next((disk.top / "jxl-photo set aside").glob("2*")) / JOURNAL, kept / "receipt-7.jsonl")
        before = jxls(d)
        put(d, 1, few)
        rc, out = run(tmp_path, ENC, d, *HERE, "--sync", "--no-overwrite-guard")
        now = jxls(d)
        assert rc == 1 and now["0001.jxl"] == before["0001.jxl"] and now["0010.jxl"] != before["0010.jxl"], out[-3000:]
    finally:
        other.away()

"""3.0.0: the originals set aside in `jxl-photo set aside` are no sources.

jxl-photo's window takes originals out of the library once their JXL was proven:
into <drive>\\jxl-photo set aside\\<date>\\..., with a journal beside them. A run
that starts at a folder above it took them for new photos without a word, made
second masters of them in there, and with a delete typed it deleted what somebody
could still put back. Every search passes over them now and says so. (The folder
here is made by hand, as the window makes it.)"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

tifffile = pytest.importorskip("tifffile")
Image = pytest.importorskip("PIL.Image")
REPO = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or Path(__file__).resolve().parent.parent)
ENC, TRA, DEC, REC = ("jxl_tiff_encoder.py", "jxl_jpeg_transcoder.py", "jxl_tiff_decoder.py",
                      "jxl_recompressor.py")
ASIDE, DATE, JOURNAL = "jxl-photo set aside", "2026-12-23 14-37", "jxlphoto_set_aside.jsonl"
OLDER = DATE + " older JXLs, keep"       # what --new-export replace put there (beta 2)
LINE = f"in '{ASIDE}': originals set aside by jxl-photo"
windows = pytest.mark.skipif(os.name != "nt", reason="junctions are Windows'")
pytestmark = pytest.mark.skipif(
    any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool")),
    reason="needs cjxl, djxl and exiftool")
DELETE = ["--delete-source", "--delete-confirm-off", "--delete-skipped"]
# script -> what it is asked with, and the ending of its sources
SEARCHES = [(ENC, []), (DEC, []), (REC, ["--distance", "2"]), (TRA, ["--from-jxl"]), (TRA, []),
            (TRA, ["--force-transcode"])]


def ids(v):
    return v if isinstance(v, str) else "-".join(v)


def _old(p, days=3):
    t = time.time() - 86400 * days
    os.utime(p, (t, t))


def _photos(d, name):
    """A TIFF, a JPEG and a JXL of one name below `d`, as an export tree."""
    y, x = np.mgrid[0:60, 0:80]
    a = np.stack([np.sin(x / 6 + c) + np.cos(y / 5 + c) for c in range(3)], -1) * .2 + .5
    e = Path(d) / "_EXPORT"
    for sub in ("TIFF16", "JPEG", "16B_JXL"):
        (e / sub).mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(e / "TIFF16" / f"{name}.tif", (a * 60000).astype(np.uint16),
                     photometric="rgb", metadata=None)
    Image.fromarray((a * 250).astype(np.uint8)).save(e / "JPEG" / f"{name}.jpg", quality=92)
    subprocess.run(["cjxl", str(e / "JPEG" / f"{name}.jpg"), str(e / "16B_JXL" / f"{name}.jxl"),
                    "-e", "1", "-d", "1", "-j", "0"], check=True, capture_output=True)
    for f in e.rglob(f"{name}.*"):
        _old(f)


def _aside(top, journal=True, name=DATE):
    d = Path(top) / ASIDE / name
    _photos(d / "lib", "gone")
    if journal:
        (d / JOURNAL).write_text('{"at": "start", "format": 1}\n', "utf-8")     # (whole: else every scan is asked)
    return d


def _run(home, script, *args, code=0, stdin=None):
    env = dict(os.environ, JXLPHOTO_SETTINGS="", JXLPHOTO_LOG_DIR=str(Path(home) / "_logs"),
               PYTHONUTF8="1", USERPROFILE=str(home), HOME=str(home))
    r = subprocess.run([sys.executable, str(REPO / script), *map(str, args)], env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=300, **({"input": stdin} if stdin else {"stdin": subprocess.DEVNULL}))
    assert code is None or r.returncode == code, (r.returncode, r.stdout[-3000:], r.stderr[-1500:])
    return r


def _state(d):
    return {str(f.relative_to(d)): (hashlib.sha256(f.read_bytes()).hexdigest(), f.stat().st_mtime_ns)
            for f in Path(d).rglob("*") if f.is_file()}


# --- found or not -----------------------------------------------------------------------

@pytest.mark.parametrize("journal", [True, False])
@pytest.mark.parametrize("mode", ["2", "3", "6", "7", "8"])
@pytest.mark.parametrize("script, more", SEARCHES, ids=ids)
def test_every_search_passes_over_the_folder(tmp_path, script, more, mode, journal):
    top = tmp_path / "photos"
    _aside(top, journal)
    out = [tmp_path / "out"] if mode == "2" else []
    r = _run(tmp_path, script, top, *out, "--mode", mode, "--dry-run", *more, code=None)
    assert ("gone." in r.stdout) != journal, r.stdout[-3000:]
    assert (LINE in r.stdout) == journal, r.stdout[-3000:]


@pytest.mark.parametrize("name", [OLDER, OLDER + " (2)", "renamed by somebody"])
@pytest.mark.parametrize("script, more", SEARCHES, ids=ids)
def test_the_folder_of_older_jxls_is_passed_over_too(tmp_path, script, more, name):
    """Beta 1 knows only the top folder's name and the journal, one level below."""
    top = tmp_path / "photos"
    d = _aside(top, name=name)
    before = _state(d)
    r = _run(tmp_path, script, top, "--mode", "8", "--sync", *more, *DELETE, code=None)
    assert "gone." not in r.stdout and LINE in r.stdout, r.stdout[-3000:]
    assert _state(d) == before


@windows
@pytest.mark.parametrize("script, more", SEARCHES[:4], ids=ids)
def test_a_junction_with_another_name_is_passed_over_too(tmp_path, script, more):
    top = tmp_path / "photos"
    top.mkdir()
    _aside(tmp_path)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(top / "other"), str(tmp_path / ASIDE)],
                   check=True, capture_output=True)
    r = _run(tmp_path, script, top, "--mode", "8", "--dry-run", *more, code=None)
    assert "gone." not in r.stdout and LINE in r.stdout, r.stdout[-3000:]


@pytest.mark.parametrize("script, more", SEARCHES[:4], ids=ids)
def test_somebodys_own_photos_beside_it_are_still_found(tmp_path, script, more):
    """A folder of that name that was there before, with photos nobody proved:
    only the dated folder with the journal is passed over."""
    top = tmp_path / "photos"
    _aside(top)
    _photos(top / ASIDE / "my own", "mine")
    _photos(top / ASIDE, "top")
    r = _run(tmp_path, script, top, "--mode", "8", "--dry-run", *more, code=None)
    assert "mine." in r.stdout and "top." in r.stdout and "gone." not in r.stdout, r.stdout[-3000:]


def test_the_wizards_plan_passes_over_it(tmp_path):
    import jxl_photo
    d = _aside(tmp_path)
    assert not [p for p in jxl_photo._walk_photos(tmp_path) if p.is_file()]
    a = jxl_photo.FolderAnalyzer(tmp_path, "tiff", "jxl").analyze()
    assert (a["total_files"], a["export_marker_paths"], a.get("subfolder_count", 0)) == (0, [], 0)
    (d / JOURNAL).unlink()
    a = jxl_photo.FolderAnalyzer(tmp_path, "tiff", "jxl").analyze()
    assert a["total_files"] == 1 and len(a["export_marker_paths"]) == 1


# --- nothing in it is touched --------------------------------------------------------------

@pytest.mark.parametrize("how", ["--sync", "--overwrite"])
@pytest.mark.parametrize("script, more", [
    (ENC, ["--mode", "8", "--effort", "1"]), (DEC, ["--mode", "3"]),
    (REC, ["--mode", "3", "--distance", "2", "--effort", "1"]),
    (TRA, ["--mode", "3", "--force-transcode", "--effort", "1"]),
    (TRA, ["--mode", "3", "--force-convert", "--distance", "0", "--effort", "1"])], ids=ids)
def test_a_deleting_run_on_the_folder_above_touches_nothing_in_it(tmp_path, script, more, how):
    top = tmp_path / "photos"
    d = _aside(top)
    _photos(top / "2024", "here")
    before = _state(d)
    r = _run(tmp_path, script, top, *more, how, *DELETE, code=None)
    assert _state(d) == before, r.stdout[-3000:]
    assert LINE in r.stdout
    assert "here" in r.stdout                   # the same run went on with the library
    # Twice: the second run has nothing new to say of it.
    _run(tmp_path, script, top, *more, how, *DELETE, code=None)
    assert _state(d) == before


@pytest.mark.parametrize("script, more", [
    (TRA, ["--mode", "3", "--repair-jbrd"]), (REC, ["--mode", "8", "--refresh-explorer-thumbnails",
                                                    "--explorer-thumbnail", "on"]),
    (REC, ["--mode", "8", "--distance", "2", "--sync", "--delete-confirm-off"]),
    (ENC, ["--mode", "8", "--restamp-moved"])], ids=ids)
def test_what_mends_files_in_place_passes_over_it_too(tmp_path, script, more):
    top = tmp_path / "photos"
    d = _aside(top)
    before = _state(d)
    r = _run(tmp_path, script, top, *more, code=None)
    assert _state(d) == before, r.stdout[-3000:]
    assert LINE in r.stdout, r.stdout[-3000:] + r.stderr[-800:]


@pytest.mark.parametrize("where", [ASIDE, f"{ASIDE}/{DATE}", f"{ASIDE}/{DATE}/lib/_EXPORT/TIFF16"])
def test_the_folder_itself_as_the_input_gives_no_source(tmp_path, where):
    """Named by hand, whole or a folder in it: a search all the same. An empty
    run that says why, with a delete too."""
    d = _aside(tmp_path / "photos")
    before = _state(d)
    r = _run(tmp_path, ENC, tmp_path / "photos" / where, "--mode", "8", "--sync", *DELETE)
    assert _state(d) == before and LINE in r.stdout


FILES = [(ENC, "TIFF16/gone.tif", []), (DEC, "16B_JXL/gone.jxl", []),
         (REC, "16B_JXL/gone.jxl", ["--distance", "2"]),
         (TRA, "JPEG/gone.jpg", ["--force-transcode"])]


@pytest.mark.parametrize("script, name, more", FILES, ids=ids)
def test_one_file_named_by_hand(tmp_path, script, name, more):
    """No search: somebody wants a copy of this very photo. It is taken, and
    stays; a run that deletes it, or puts another in its place, is refused."""
    d = _aside(tmp_path / "photos")
    f, out = d / "lib" / "_EXPORT" / name, tmp_path / "out"
    before = _state(d)
    r = _run(tmp_path, script, f, out, "--mode", "0", *more, *DELETE, code=2)
    assert "set aside by jxl-photo" in r.stderr and not list(out.glob("*"))
    _run(tmp_path, script, f, out, "--mode", "0", *more)
    assert len([x for x in out.iterdir() if x.stem == "gone"]) == 1
    if script == REC:
        for a in (["--mode", "8"], ["--mode", "0"], [d / "lib" / "_EXPORT" / "16B_JXL", "--mode", "0"]):
            _run(tmp_path, script, f, *a, *more, "--delete-confirm-off", code=2)
    assert _state(d) == before


@pytest.mark.parametrize("script, name, more", FILES, ids=ids)
def test_no_run_writes_into_the_folder(tmp_path, script, name, more):
    """Not even where nothing would be replaced: the way back is the only way
    out, and nothing else comes in."""
    top = tmp_path / "photos"
    d = _aside(top)
    _photos(top / "2024", "gone")
    before = _state(d)
    source = (top / "2024" / "_EXPORT" / name).parent
    for out in (d / "lib" / "_EXPORT" / name, d / "new"):
        r = _run(tmp_path, script, source, out.parent if out.suffix else out, "--mode", "2",
                 "--overwrite", *more, code=2)
        assert "no run writes there" in r.stderr
    assert _state(d) == before


@pytest.mark.parametrize("mode", [None, *range(9)])
@pytest.mark.parametrize("script, name, more", FILES + [
    (TRA, "16B_JXL/gone.jxl", ["--force-convert", "--decode"])], ids=ids)
def test_one_file_whose_output_would_land_there(tmp_path, script, name, more, mode):
    """No output folder given, or a mode that takes none: it lies beside the file.
    Also over an older photo of that name, and beside the dated folder."""
    top = tmp_path / "photos"
    d = _aside(top)
    e = d / "lib" / "_EXPORT" / name
    direct = d / e.name
    shutil.copy2(e, direct)
    for ending in (".jxl", ".tif", ".jpg"):
        if ending != e.suffix:
            shutil.copy2(next(d.rglob(f"_EXPORT/*/gone{ending}")), direct.with_suffix(ending))
            _old(direct.with_suffix(ending), 9)
    before = _state(top)
    m = [] if mode is None else ["--mode", str(mode)]
    for f, out in ((e, []), (direct, []), (direct, [tmp_path / "out"])):
        if out and mode in (None, 0, 2):
            continue                            # taken: test_one_file_named_by_hand
        for how in (["--sync"], ["--overwrite"], ["--dry-run"]):
            _run(tmp_path, script, f, *out, *m, *more, *how, code=2 if mode not in (6, 7) else None)
            assert _state(top) == before, (f, out, how)


@pytest.mark.parametrize("script, more", [
    (TRA, ["--repair-jbrd"]), (TRA, ["--new-export", "replace", "--force-transcode"]),
    (REC, ["--refresh-explorer-thumbnails"])], ids=ids)
def test_a_file_in_it_is_not_mended_either(tmp_path, script, more):
    d = _aside(tmp_path / "photos")
    before = _state(d)
    f = d / "lib" / "_EXPORT" / ("JPEG/gone.jpg" if "--new-export" in more else "16B_JXL/gone.jxl")
    _run(tmp_path, script, f, *more, code=2)
    r = _run(tmp_path, script, f, *([tmp_path / "out", "--mode", "2"] if "--new-export" in more
                                    else []), *more, code=2)
    assert "replaces them, never takes one" in r.stderr     # not only for where it would write
    assert _state(d) == before


def test_a_serve_process_takes_the_file_it_is_given(tmp_path):
    """photo-backup sends its files one by one; serve never deletes."""
    d = _aside(tmp_path / "photos")
    before, out = _state(d), tmp_path / "out"
    out.mkdir()
    job = {"id": "1", "input": str(d / "lib" / "_EXPORT" / "TIFF16" / "gone.tif"),
           "output": str(out)}
    r = _run(tmp_path, ENC, "--serve", "--mode", "0", "--effort", "1", stdin=json.dumps(job) + "\n")
    answer = json.loads(r.stdout.splitlines()[1])
    assert answer["exit"] == 0 and (out / "gone.jxl").exists() and _state(d) == before
    del job["output"]
    r = _run(tmp_path, ENC, "--serve", "--mode", "0", "--effort", "1", stdin=json.dumps(job) + "\n",
             code=None)
    assert json.loads(r.stdout.splitlines()[1])["exit"] != 0 and _state(d) == before, r.stdout


# --- a preset, its list, chosen rows ---------------------------------------------------------

@pytest.mark.parametrize("rows, how", [(None, []), ([1], []), (None, ["--overwrite"]),
                                       (None, ["--dry-run"])])
def test_a_preset_over_the_folder_above(tmp_path, rows, how):
    app, top = tmp_path / "app", tmp_path / "photos"
    app.mkdir()
    for f in REPO.glob("jxl_*.py"):
        shutil.copy2(f, app)
    d = _aside(top)
    _photos(top / "2024", "here")
    (tmp_path / "other").mkdir()
    lines = [[str(top), str(top), 6, {}], [str(tmp_path / "other"), str(tmp_path / "other"), 6, {}]]
    (tmp_path / "list.csv").write_text(
        "Source,Destination,Mode\n" + "".join(f'"{s}","{t}",{m}\n' for s, t, m, _o in lines), "utf-8")
    preset = {"last_input_dir": "", "last_origin_format": "tiff", "last_dest_format": "jxl",
              "last_output_mode": 99, "last_workers": 2, "last_effort": 1, "last_distance": 0.05,
              "last_conversion_type": "jxl_tiff_encoder", "last_expert_flags": "",
              "last_mode_config": {"export_marker": "_EXPORT"},
              "last_manifest_path": str(tmp_path / "list.csv")}
    (app / ".jxl_tools_config.json").write_text(json.dumps({"presets": {"P": preset}}), "utf-8")
    more = list(how)
    if rows:
        (tmp_path / "rows.json").write_text(json.dumps(
            {"schema": 1, "preset": "P", "list": lines, "run": rows}), "utf-8")
        more += ["--rows", str(tmp_path / "rows.json")]
    before = _state(d)
    env = dict(os.environ, USERPROFILE=str(tmp_path), PYTHONUTF8="1", JXLPHOTO_SETTINGS="",
               JXLPHOTO_LOG_DIR=str(tmp_path / "_logs"))
    r = subprocess.run([sys.executable, str(app / "jxl_photo.py"), "--run-preset", "P", *more],
                       env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       stdin=subprocess.DEVNULL, timeout=300)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-1500:]
    assert _state(d) == before and LINE in r.stdout, r.stdout[-3000:]
    assert (top / "2024" / "_EXPORT" / "16B_JXL" / "here.jxl").exists()

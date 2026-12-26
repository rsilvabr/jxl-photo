#!/usr/bin/env python3
"""3.0.0-dev2 (K2): `--keep-folders`, mode 2 with the subfolders of the input, in
the four scripts and as the column KeepFolders of a folder list.

Without it mode 2 puts every file into one folder and stops at two of one name.
Every case runs the real scripts in a folder with Japanese, brackets, a space
and a %, and asks which photo each output holds: two files of one name in two
subfolders are the whole point.

Another checkout can be tested: JXLPHOTO_SCRIPTS_UNDER_TEST.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from _r128_helpers import HOSTILE, SCRIPTS, env, load, needs_tools, run, summary
from _r130_helpers import FAST, holds, write_jpeg, write_png, write_tiff
from test_v300_k1_rows import Kit, preset, write_csv

ENC, DEC = "jxl_tiff_encoder", "jxl_tiff_decoder"
REC, TRA = "jxl_recompressor", "jxl_jpeg_transcoder"
KEEP = ("--mode", "2", "--keep-folders")

# name -> (script, its options, how a source is made, the endings)
ROUTES = {
    "tiff to jxl": (ENC, FAST + ("--distance", "0.1"), "tif", ".jxl"),
    "jxl to tiff": (DEC, ("--workers", "2"), "jxl", ".tif"),
    "jxl to jxl": (REC, FAST + ("--distance", "1"), "jxl", ".jxl"),
    "jpeg to jxl": (TRA, ("--force-transcode", "--workers", "2"), "jpg", ".jxl"),
    "jpeg to jxl lossy": (TRA, ("--force-convert", "--from-jpeg", "--workers", "2"), "jpg", ".jxl"),
    "png to jxl": (TRA, ("--force-convert", "--workers", "2"), "png", ".jxl"),
    "jxl to jpeg": (TRA, ("--force-convert", "--decode", "--format", "jpeg", "--workers", "2"),
                    "jxl", ".jpg"),
    "jxl to jpeg, auto": (TRA, ("--from-jxl", "--workers", "2"), "jxl", ".jpg"),
}
# Where the photos lie: one name three times, one photo at the top, a name of its own deep down.
PLACES = {"DSC_1": 1, "2024 [final]/DSC_1": 2, "2025 100%d/写真 (1)/DSC_1": 3, "2025 100%d/other": 2}
_JXL = {}


@pytest.fixture(scope="session")
def masters(tmp_path_factory):
    """One lossless JXL of each photo, made by the encoder."""
    d = tmp_path_factory.mktemp("k2")
    for n in (1, 2, 3):
        write_tiff(d / "in" / f"{n}.tif", n)
    rc, out = run(d, ENC, d / "in", d / "out", "--mode", "0", "--distance", "0", *FAST)
    assert rc == 0, out[-2000:]
    return d / "out"


@pytest.fixture
def lib(tmp_path, masters):
    """lib("tif") = the input folder with PLACES in that format."""
    def make(kind, root=None, places=PLACES):
        root = root or tmp_path / HOSTILE / "in"
        for place, n in places.items():
            f = root / f"{place}.{kind}"
            f.parent.mkdir(parents=True, exist_ok=True)
            if kind == "jxl":
                # each its own file: a copy would name the TIFF of another
                shutil.copy(masters / f"{n}.jxl", f)
            else:
                {"tif": write_tiff, "jpg": write_jpeg, "png": write_png}[kind](f, n)
        return root
    return make


def made(out, ending):
    """{place: photo} of what lies in the output folder."""
    found = {}
    for f in out.rglob(f"*{ending}"):
        # djxl itself opens no path over 260 characters
        short = shutil.copy(f, out.parent / f"look{ending}")
        found[f.relative_to(out).with_suffix("").as_posix()] = holds(Path(short))
        os.remove(short)
    return found


def state(root):
    return {str(f.relative_to(root)): (f.stat().st_mtime_ns, f.stat().st_size)
            for f in root.rglob("*") if f.is_file()}


@needs_tools
@pytest.mark.parametrize("route", ROUTES)
def test_the_subfolders_stay_and_a_second_run_has_nothing_to_do(tmp_path, lib, route):
    script, opts, kind, ending = ROUTES[route]
    src = lib(kind)
    before = state(src)
    out = tmp_path / HOSTILE / "out 出力"
    rc, dry = run(tmp_path, script, src, out, *KEEP, *opts, "--sync", "--dry-run", "--summary-json")
    assert rc == 0 and summary(dry)["ok"] == 4 and not out.exists(), dry[-2000:]
    rc, said = run(tmp_path, script, src, out, *KEEP, *opts, "--sync", "--summary-json")
    assert rc == 0, said[-3000:]
    assert made(out, ending) == PLACES
    assert state(src) == before
    after = state(out)
    rc, said = run(tmp_path, script, src, out, *KEEP, *opts, "--sync", "--summary-json")
    assert rc == 0 and state(out) == after, said[-2000:]
    assert (summary(said)["ok"], summary(said)["skipped"]) == (0, 4), said[-2000:]


@needs_tools
@pytest.mark.parametrize("route", ROUTES)
def test_without_the_option_two_of_one_name_still_stop_the_run(tmp_path, lib, route):
    """As ever: exit 2, nothing written; and single names go flat."""
    script, opts, kind, ending = ROUTES[route]
    src = lib(kind)
    out = tmp_path / HOSTILE / "out"
    rc, said = run(tmp_path, script, src, out, "--mode", "2", *opts)
    assert rc == 2 and not out.exists(), said[-2000:]
    for f in list(src.rglob("DSC_1.*"))[1:]:
        f.unlink()
    rc, said = run(tmp_path, script, src, out, "--mode", "2", *opts)
    assert rc == 0 and set(made(out, ending)) == {"DSC_1", "other"}, said[-2000:]


@needs_tools
@pytest.mark.parametrize("route", ["tiff to jxl", "jxl to tiff", "jxl to jxl", "jpeg to jxl"])
def test_a_path_over_260_characters(tmp_path, lib, route):
    script, opts, kind, ending = ROUTES[route]
    deep = "/".join(["春の山 [long] folder name 100%"] * 4)
    # the output, not the input, is what grows past the limit
    root = tmp_path / "s"
    src = lib(kind, root, {f"{deep}/DSC_1": 1, "DSC_1": 2})
    out = tmp_path / HOSTILE / ("o" * max(20, 270 - len(str(tmp_path)) - len(deep) - len(HOSTILE)))
    assert len(str(out / deep / "DSC_1")) > 262
    rc, said = run(tmp_path, script, src, out, *KEEP, *opts, "--sync")
    assert rc == 0, said[-3000:]
    assert made(out, ending) == {f"{deep}/DSC_1": 1, "DSC_1": 2}


@needs_tools
def test_a_staging_folder(tmp_path, lib):
    src, out = lib("tif"), tmp_path / HOSTILE / "out"
    rc, said = run(tmp_path, ENC, src, out, *KEEP, *FAST, "--staging", tmp_path / "stag 写")
    assert rc == 0 and made(out, ".jxl") == PLACES, said[-2000:]


@needs_tools
def test_a_single_file_goes_into_the_output_folder(tmp_path, lib):
    out = tmp_path / HOSTILE / "out"
    for route in ("tiff to jxl", "jxl to tiff", "jxl to jxl", "jpeg to jxl", "jpeg to jxl lossy"):
        script, opts, kind, ending = ROUTES[route]
        f = lib(kind) / "2024 [final]" / f"DSC_1.{kind}"
        rc, said = run(tmp_path, script, f, out / route, *KEEP, *opts)
        assert rc == 0 and made(out / route, ending) == {"DSC_1": 2}, (route, said[-2000:])


@needs_tools
def test_the_pages_of_a_tiff_stay_together_and_come_back(tmp_path):
    import tifffile
    from _r130_helpers import pixels, scene
    src, jxl, back = (tmp_path / HOSTILE / d for d in ("in", "jxl", "back"))
    for sub, n in (("a", 1), ("b", 2)):
        (src / sub).mkdir(parents=True)
        with tifffile.TiffWriter(str(src / sub / "scan.tif")) as t:
            for page in (n, 3):
                t.write(pixels(scene(page)), photometric="rgb", metadata=None)
    rc, said = run(tmp_path, ENC, src, jxl, *KEEP, *FAST, "--distance", "0")
    assert rc == 0, said[-2000:]
    assert made(jxl, ".jxl") == {"a/scan": 1, "a/scan_page1": 3, "b/scan": 2, "b/scan_page1": 3}
    rc, said = run(tmp_path, DEC, jxl, back, *KEEP)
    assert rc == 0 and made(back, ".tif") == {"a/scan": 1, "b/scan": 2}, said[-2000:]
    assert all(len(tifffile.TiffFile(str(f)).pages) >= 2 for f in back.rglob("*.tif"))


REFUSED = {
    "no output folder": (["{in}", *KEEP], "needs an output folder"),
    "mode 0": (["{in}", "{out}", "--mode", "0", "--keep-folders"], "for mode 2"),
    "mode 1": (["{in}", "{out}", "--mode", "1", "--keep-folders"], "for mode 2"),
    "mode 3": (["{in}", "{out}", "--mode", "3", "--keep-folders"], "for mode 2"),
    "mode 6": (["{in}", "{out}", "--mode", "6", "--keep-folders"], "for mode 2"),
    "mode 8": (["{in}", "{out}", "--mode", "8", "--keep-folders"], "for mode 2"),
    "no mode": (["{in}", "{out}", "--keep-folders"], "for mode 2"),
    "a delete": (["{in}", "{out}", *KEEP, "--delete-source", "--delete-confirm-off"],
                 "never runs with a delete"),
    "a dry run of a delete": (["{in}", "{out}", *KEEP, "--delete-source", "--dry-run"],
                              "never runs with a delete"),
    "into itself": (["{in}", "{in}", *KEEP], "not the input folder"),
    "into the folder above": (["{in}", "{in}/..", *KEEP], "nor one above it"),
}


@pytest.mark.parametrize("script,kind", [(ENC, "tif"), (DEC, "jxl"), (REC, "jxl"), (TRA, "jpg")])
@pytest.mark.parametrize("case", REFUSED)
def test_refused_before_anything_is_written(tmp_path, script, kind, case):
    args, words = REFUSED[case]
    src, out = tmp_path / HOSTILE / "in", tmp_path / HOSTILE / "out"
    (src / "a").mkdir(parents=True)
    (src / "a" / f"x.{kind}").write_bytes(b"x")
    rc, said = run(tmp_path, script, *[a.format(**{"in": src, "out": out}) for a in args])
    assert rc == 2 and words in " ".join(said.split()), said[-1500:]
    assert not out.exists() and [f.name for f in src.rglob("*")] == ["a", f"x.{kind}"]


@pytest.mark.parametrize("script,kind", [(ENC, "tif"), (DEC, "jxl"), (REC, "jxl"), (TRA, "jpg")])
def test_a_script_set_to_delete_is_a_delete(tmp_path, script, kind):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    shutil.copy(SCRIPTS / "jxl_photo_common.py", scripts)
    text = (SCRIPTS / f"{script}.py").read_text(encoding="utf-8")
    assert text.count("\nDELETE_SOURCE = False") == 1
    (scripts / f"{script}.py").write_text(
        text.replace("\nDELETE_SOURCE = False", "\nDELETE_SOURCE = True"), encoding="utf-8")
    src = tmp_path / HOSTILE
    src.mkdir()
    (src / f"x.{kind}").write_bytes(b"x")
    r = subprocess.run([sys.executable, str(scripts / f"{script}.py"), str(src),
                        str(tmp_path / "out"), *KEEP], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env(tmp_path),
                       stdin=subprocess.DEVNULL)
    assert r.returncode == 2 and "never runs with a delete" in " ".join(
        (r.stdout + r.stderr).split()), r.stdout + r.stderr


# ---- a folder list and a preset, in this process ----------------------------

HEAD = "Source,Destination,Mode,Direction,KeepFolders"


@pytest.fixture
def kit(tmp_path, monkeypatch, capsys):
    k = Kit(tmp_path, monkeypatch, capsys)
    for d in ("a/x", "a/y", "b/x"):
        (tmp_path / HOSTILE / d).mkdir(parents=True)
    k.lib = tmp_path / HOSTILE
    return k


def photos(kit, *names):
    for n in names:
        (kit.lib / n).write_bytes(b"x")


def a_list(kit, *rows, direction="tiff2jxl", head=HEAD, **more):
    csv = write_csv(kit.lib / "list.csv", head,
                    [r.format(d=direction, lib=kit.lib) for r in rows])
    origin, dest = direction.split("2")
    kinds = {"tiff2jxl": "jxl_tiff_encoder", "jxl2tiff": "jxl_tiff_decoder",
             "jxl2jxl": "jxl_recompress", "jpeg2jxl": "transcode_lossless",
             "jxl2jpeg": "jxl_to_jpeg_force", "jxl2png": "jxl_to_png"}
    kit.presets(P=preset(csv, origin=origin, dest=dest, kind=kinds[direction], **more))
    return kit.run("--run-preset", "P")


@pytest.mark.parametrize("direction", ["tiff2jxl", "jxl2tiff", "jxl2jxl", "jpeg2jxl",
                                       "jxl2jpeg", "jxl2png"])
def test_the_column_reaches_the_script_of_that_row_only(kit, direction):
    code, out = a_list(kit, "a,out1,2,{d},yes", "b,out2,2,{d},", direction=direction)
    assert code == 0, out[-2000:]
    assert ["--keep-folders" in c for c in kit.calls] == [True, False]
    assert "KeepFolders" in out


def test_the_column_wins_over_the_presets_own_choice(kit):
    code, out = a_list(kit, "a,out1,2,{d},no", "b,out2,2,{d},", "b/x,,3,{d},",
                       last_mode_config={"keep_folders": True})
    assert code == 2 and not kit.calls          # b/x lies in b: refused as ever
    code, out = a_list(kit, "a,out1,2,{d},no", "b,out2,2,{d},", "c,,3,{d},",
                       last_mode_config={"keep_folders": True})
    assert ["--keep-folders" in c for c in kit.calls] == [False, True], out[-2000:]


@pytest.mark.parametrize("row,words", [
    ("a,out,2,{d},ja", "'ja' is not yes or no"),
    ("a,out,2,{d},1", "'1' is not yes or no"),
    ("a,out,3,{d},yes", "only applies to Mode 2 rows with a Destination"),
    ("a,out,0,{d},yes", "only applies to Mode 2 rows"),
    ("a,out,,{d},yes", "only applies to Mode 2 rows"),
    ("a,,2,{d},yes", "only applies to Mode 2 rows with a Destination"),
    ("a,a,2,{d},yes", "only applies to Mode 2 rows with a Destination"),
    ("a/x,a,2,{d},yes", "nor one above it"),
])
def test_a_wrong_cell_refuses_the_list(kit, row, words):
    code, out = a_list(kit, row, "b,out2,2,{d},")
    assert code == 2 and not kit.calls, out[-2000:]
    assert words in " ".join(out.split()), out[-2000:]


def test_never_with_a_delete(kit):
    for more in ({"last_advanced_options": {"delete_source": True}},
                 {"last_expert_flags": "--delete-source"}):
        for mode, rows in ((99, True), (2, False)):
            kit.presets(P=preset(write_csv(kit.lib / "l.csv", HEAD, ["a,out,2,tiff2jxl,yes"]),
                                 mode=mode, last_input_dir=str(kit.lib / "a"),
                                 last_mode_config={"output_dir": str(kit.lib / "out"),
                                                   "keep_folders": not rows}, **more))
            # --dry-run: an unattended delete is refused before this rule otherwise
            code, out = kit.run("--run-preset", "P", "--dry-run")
            assert code == 2 and not kit.calls, out[-2000:]
            assert "never runs with a delete" in " ".join(out.split()) or \
                "cannot run with: Delete originals" in " ".join(out.split()), out[-2000:]


def test_two_rows_that_meet_in_one_subfolder_are_refused(kit):
    photos(kit, "a/x/DSC_1.tif", "b/x/DSC_1.tif")
    code, out = a_list(kit, "a,out,2,{d},yes", "b,out,2,{d},yes")
    assert code == 1 or code == 2
    assert not kit.calls and "same output" in " ".join(out.split()), out[-2000:]


def test_rows_that_only_flat_would_meet_run(kit):
    photos(kit, "a/x/DSC_1.tif", "a/y/DSC_1.tif", "a/DSC_1.tif", "b/DSC_2.tif", "b/x/DSC_2.tif")
    code, out = a_list(kit, "a,out,2,{d},yes", "b,out,2,{d},yes")
    assert code == 0 and len(kit.calls) == 2, out[-2000:]


def test_a_preset_of_one_folder_keeps_the_choice(kit):
    kit.presets(P=preset(folder=kit.lib / "a", mode=2,
                         last_mode_config={"output_dir": str(kit.lib / "out"), "keep_folders": True}))
    code, out = kit.run("--run-preset", "P")
    assert code == 0 and "--keep-folders" in kit.calls[0], out[-2000:]
    assert kit.calls[0][3] == str(kit.lib / "out")
    # through the saved form of a preset, both of its halves
    w = load("jxl_photo")
    saved = w._preset_v2(preset(folder=kit.lib / "a", mode=2, last_mode_config={
        "output_dir": "o", "keep_folders": True}))
    assert w._preset_session(json.loads(json.dumps(saved)))["last_mode_config"]["keep_folders"] is True


@pytest.mark.parametrize("flags", [None, "--verify-roundtrip"])
def test_a_version_before_this_one_refuses_that_preset(kit, flags):
    """v2.31.3 knows no such option: it put every photo into one folder, exit 0.
    It checks the expert flags of a preset, both copies of them say it."""
    w = load("jxl_photo")
    session = preset(folder=kit.lib / "a", mode=2, last_expert_flags=flags, last_mode_config={
        "output_dir": str(kit.lib / "out"), "keep_folders": True})
    saved = json.loads(json.dumps(w._preset_v2(session)))
    for old in (saved["last_expert_flags"], saved["job"]["expert_flags"]):
        assert old.split() == [*(flags or "").split(), "--keep-folders"]
    # read again it is the one option, and saved again the one flag
    now = w._preset_session(saved)
    assert now.get("last_expert_flags") == flags and w._preset_v2(now)["job"] == saved["job"]
    kit.presets(P=saved)
    code, out = kit.run("--run-preset", "P")
    assert code == 0 and kit.calls[0].count("--keep-folders") == 1, out[-2000:]
    # without the option, or in a list, the flags are the user's own
    for other in (dict(session, last_mode_config={}), dict(session, last_output_mode="99")):
        assert w._preset_v2(other).get("last_expert_flags") == flags


def test_another_mode_never_gets_it(kit):
    kit.presets(P=preset(folder=kit.lib / "a", mode=3, last_mode_config={"keep_folders": True}))
    code, out = kit.run("--run-preset", "P")
    assert code == 0 and "--keep-folders" not in kit.calls[0], out[-2000:]


@needs_tools
def test_a_list_with_the_real_scripts(tmp_path, lib):
    """Three lines in a chain are for the window; here one list, run twice."""
    src = lib("tif")
    home = tmp_path / "home"
    home.mkdir()
    csv = write_csv(tmp_path / HOSTILE / "list.csv", HEAD, [f'"{src}","{src} - JXL",2,tiff2jxl,yes'])
    (home / ".jxl_tools_config.json").write_text(json.dumps({"presets": {"P": preset(csv)}}),
                                                 encoding="utf-8")
    cmd = [sys.executable, str(SCRIPTS / "jxl_photo.py"), "--run-preset", "P"]
    e = {**env(tmp_path), "USERPROFILE": str(home), "HOME": str(home)}
    for ok, left in ((4, 0), (0, 4)):
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=e, stdin=subprocess.DEVNULL)
        assert r.returncode == 0, r.stdout[-3000:]
        total = next(ln for ln in r.stdout.splitlines() if "TOTAL files" in ln).split()
        assert (int(total[2]), int(total[4])) == (ok, left), total
        assert made(src.parent / f"{src.name} - JXL", ".jxl") == PLACES

"""3.0.0-beta2: what tiff-workflow keeps or left unfinished is no photo.

tiff-workflow puts each TIFF it made smaller into a folder OLD_TIFFs (OLD_TIFF, OLD_PADDED)
beside it, and a run of it that was ended leaves a file `<name>.<8 hex>_<12 hex>.tif`. A run
of these scripts took both for photos: masters, copies and phone copies of the same photo a
second time. Every search for TIFFs, and every one for JXLs to make copies of, passes over
them now, and one line says how many. The folder itself, or a file, given by name is taken."""
import json
import os
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest
from test_v300_aside_folder import DEC, DELETE, ENC, REC, TRA, _photos, _run, _state

import jxl_photo
import jxl_photo_common as common

pytestmark = pytest.mark.skipif(any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool")),
                                reason="needs cjxl, djxl and exiftool")
LINE = "file(s) of tiff-workflow"
KEEPS = ["OLD_TIFFs", "old_tiff", "Old_Padded"]
UNFINISHED = ["new.tif.1a2b3c4d_0123456789ab.tif", "1a2b3c4d_0123456789ab_new.TIFF",
              "20190815_201908151430_scan.tif.1a2b3c4d_0123456789ab.tif"]
DATED = ["20190815_201908151430_scan.tif", "x.20190815_201908151430.tif"]
SMALL = ["--distance", "2", "--effort", "1", "--on-downgrade", "convert", "--on-unknown", "convert"]


@pytest.fixture
def lib(tmp_path):
    """An event with TIFF16, JPEG and 16B_JXL, each with a photo "new"; "kept" lies in a folder
    of tiff-workflow in each of them."""
    top = tmp_path / "photos"
    _photos(top, "new")
    e = top / "_EXPORT"
    for d, end in (("TIFF16", "tif"), ("16B_JXL", "jxl")):
        for n, name in enumerate(KEEPS):
            (e / d / name).mkdir()
            shutil.copy2(e / d / f"new.{end}", e / d / name / f"kept{n}.{end}")
    return types.SimpleNamespace(home=tmp_path, top=top, e=e, tiffs=e / "TIFF16", jxls=e / "16B_JXL")


def _passed(r):
    return [int(ln.split(LINE)[0].split()[-1]) for ln in r.stdout.splitlines() if LINE in ln]


@pytest.mark.parametrize("mode", ["2", "3", "4", "5", "6", "7", "8"])
@pytest.mark.parametrize("script, more", [(ENC, []), (REC, SMALL), (TRA, ["--from-jxl"]),
                                          (TRA, ["--force-convert", "--decode"])],
                         ids=["masters", "small copies", "auto", "JPEG copies"])
def test_every_mode_passes_over_them_and_says_how_many(lib, script, more, mode):
    out = [lib.home / "out"] if mode == "2" else []
    r = _run(lib.home, script, lib.top, *out, "--mode", mode, "--dry-run", *more, code=None)
    assert "new." in r.stdout and "kept" not in r.stdout, r.stdout[-3000:]
    assert _passed(r) == [3], r.stdout[-3000:]


@pytest.mark.parametrize("name", KEEPS)
def test_the_folder_itself_is_taken(lib, name):
    for at in (lib.tiffs / name, lib.tiffs / name / "below"):
        if at.name == "below":
            at.mkdir()
            shutil.copy2(lib.tiffs / "new.tif", at / "kept9.tif")
        r = _run(lib.home, ENC, at, "--mode", "3", "--dry-run")
        assert "kept" in r.stdout and not _passed(r)
    r = _run(lib.home, ENC, lib.tiffs / name / f"kept{KEEPS.index(name)}.tif", "--mode", "0", "--dry-run")
    assert "kept" in r.stdout and not _passed(r)
    r = _run(lib.home, ENC, lib.top, "--mode", "7", "--export-subfolder", name, "--dry-run")
    assert "Files found: 0" in r.stdout                      # (it lies in TIFF16, not below the marker)
    shutil.move(lib.tiffs / name, lib.e / name)
    r = _run(lib.home, ENC, lib.top, "--mode", "7", "--export-subfolder", name, "--dry-run")
    assert f"kept{KEEPS.index(name)}" in r.stdout and "new." not in r.stdout


def test_only_the_whole_name_counts(lib):
    for name in ("OLD_TIFFs 2020", "MY_OLD_TIFFs", "OLD"):
        (lib.tiffs / name).mkdir()
        shutil.copy2(lib.tiffs / "new.tif", lib.tiffs / name / f"mine {name}.tif")
    r = _run(lib.home, ENC, lib.top, "--mode", "8", "--dry-run")
    assert all(f"mine {n}" in r.stdout for n in ("OLD_TIFFs 2020", "MY_OLD_TIFFs", "OLD")) and _passed(r) == [3]


@pytest.mark.parametrize("mode", ["0", "1", "3", "7"])
def test_an_unfinished_file_is_no_photo_wherever_it_lies(lib, mode):
    for name in KEEPS:
        shutil.rmtree(lib.tiffs / name)
    for n in UNFINISHED + DATED:
        shutil.copy2(lib.tiffs / "new.tif", lib.tiffs / n)
    r = _run(lib.home, ENC, lib.top if mode == "7" else lib.tiffs, "--mode", mode, "--dry-run")
    assert _passed(r) == [3] and "1a2b3c4d" not in r.stdout and all(Path(n).stem in r.stdout for n in DATED)
    r = _run(lib.home, ENC, lib.tiffs / UNFINISHED[0], "--mode", "0", "--dry-run")
    assert "1a2b3c4d" in r.stdout


def test_a_master_made_of_an_unfinished_file_gets_no_copy(lib):
    for name in KEEPS:
        shutil.rmtree(lib.jxls / name)
    for n in UNFINISHED:
        shutil.copy2(lib.jxls / "new.jxl", (lib.jxls / n).with_suffix(".jxl"))
    r = _run(lib.home, REC, lib.jxls, "--mode", "0", lib.home / "x", "--dry-run", *SMALL, code=None)
    assert _passed(r) == [3] and "1a2b3c4d" not in r.stdout


def test_nobody_elses_names_are_taken_for_one():
    tw = pytest.importorskip("tiff_workflow.common") if "tiff_workflow" in sys.modules else None
    for n, is_one in [(n, True) for n in UNFINISHED] + [(n, False) for n in DATED + [
            "IMG_1a2b3c4d.tif", "1a2b3c4d_0123456789ab.tif", "new.1a2b3c4d_0123456789a.tif",
            "0123456789abcdef0123456789abcdef_new.tif", "new.1a2b3c4d_0123456789ab.jpg"]]:
        assert common._unfinished_by_tiff_workflow(n) is is_one, n
        assert tw is None or tw.is_leftover_name(n) is is_one


def test_with_the_users_own_list(lib):
    r = _run(lib.home, ENC, lib.top, "--mode", "8", "--dry-run", "--exclude-folders", "OLD_TIFFs;OLD_TIFF")
    assert "Excluded 2 file(s)" in r.stdout and _passed(r) == [1] and "kept" not in r.stdout
    r = _run(lib.home, ENC, lib.top, "--mode", "8", "--dry-run", "--exclude-folders", "")
    assert _passed(r) == [3] and "kept" not in r.stdout


def test_a_run_that_deletes_leaves_all_of_it(lib):
    before = {k: v for d in (lib.tiffs, lib.jxls) for k, v in _state(d).items() if "kept" in k}
    r = _run(lib.home, ENC, lib.top, "--mode", "6", "--effort", "1", "--overwrite", "--no-overwrite-guard",
             code=None)
    shutil.rmtree(lib.jxls / "x", ignore_errors=True)
    r = _run(lib.home, ENC, lib.tiffs, "--mode", "3", "--sync", "--effort", "1", *DELETE, code=None)
    assert not (lib.tiffs / "new.tif").exists(), r.stdout[-3000:]
    assert {k: v for d in (lib.tiffs, lib.jxls) for k, v in _state(d).items() if "kept" in k} == before


def test_what_gives_tiffs_back_gives_all(lib):
    r = _run(lib.home, DEC, lib.top, "--mode", "6", "--dry-run", code=None)
    assert all(f"kept{n}" in r.stdout for n in range(3)) and not _passed(r)


def test_free_up_space_never_offers_one(lib):
    _run(lib.home, ENC, lib.tiffs, "--mode", "3", "--effort", "1")
    for n, name in enumerate(KEEPS):             # masters of them, from an earlier version
        _run(lib.home, ENC, lib.tiffs / name / f"kept{n}.tif", lib.tiffs / name / "JXL_16bits", "--mode", "0",
             "--effort", "1")
    out = lib.home / "look.json"
    _run(lib.home, ENC, lib.tiffs, "--mode", "3", "--set-aside-look", out)
    run, = json.loads(out.read_text("utf-8"))["runs"]
    assert [os.path.basename(p["source"]) for p in run["photos"]] == ["new.tif"]


# --- the wizard: what it counts and proposes ---------------------------------------------------

def test_the_wizards_plan(lib):
    of = lambda o, d, top=lib.top: jxl_photo.FolderAnalyzer(top, o, d).analyze()
    a = of("tiff", "jxl")
    assert (a["total_files"], a["recommended_mode"], list(a["file_distribution"])) == (1, 7, [os.path.join("_EXPORT", "TIFF16")])
    assert (of("jxl", "jxl")["total_files"], of("jxl", "tiff")["total_files"]) == (1, 4)
    a = of("tiff", "jxl", lib.tiffs)             # no "folder names contain 'tiff'", no subfolder
    assert (a["total_files"], a["recommended_mode"], a["has_subfolders"]) == (1, 0, False)
    assert of("tiff", "jxl", lib.tiffs / "OLD_TIFFs")["total_files"] == 1
    # A folder of kept originals right below the export folder is not the one mode 7 is for.
    shutil.move(lib.tiffs / "OLD_TIFFs", lib.e / "A" / "OLD_TIFFs")
    shutil.move(lib.tiffs / "Old_Padded", lib.e / "OLD_PADDED")
    an = jxl_photo.FolderAnalyzer(lib.top, "tiff", "jxl")
    r = an.analyze()
    assert r["recommended_mode"] == 7
    maps = an.compute_folder_mappings(r, 7)
    assert [(Path(m[0]).name, m[2]) for m in maps] == [("TIFF16", 1)]


def test_auto_mode_says_what_it_passes_over(lib):
    """In the words of the scripts. A folder whose TIFFs all lie in an own OLD_TIFF was "Total TIFF files: 0"
    and no word more."""
    def said(o, d, top):
        an = jxl_photo.FolderAnalyzer(top, o, d)
        a = an.analyze()
        return a["total_files"], [ln.strip() for ln in an.format_report(a).splitlines() if LINE in ln]
    assert said("tiff", "jxl", lib.top) == (1, [common._tiff_workflow_words(3)])
    assert said("jxl", "jxl", lib.top) == (1, [common._tiff_workflow_words(3)])
    assert said("jxl", "tiff", lib.top) == (4, [])                  # what gives TIFFs back takes them all
    assert said("tiff", "jxl", lib.tiffs / "OLD_TIFFs") == (1, [])  # the folder itself was given
    (lib.tiffs / "new.tif").unlink()
    (lib.tiffs / "OLD_TIFFs" / "notes.txt").write_text("x", "utf-8")
    assert said("tiff", "jxl", lib.tiffs) == (0, [common._tiff_workflow_words(3)])
    for name in KEEPS:
        shutil.rmtree(lib.tiffs / name)
    assert said("tiff", "jxl", lib.tiffs) == (0, [])


@pytest.mark.parametrize("own", ["", "OLD_TIFFs"])
def test_a_folder_list(lib, own):
    """One row for the event, one whose Source is such a folder itself (of another event: the
    wizard refuses a list with one row below another)."""
    shutil.rmtree(lib.jxls)
    alone = lib.home / "other" / "OLD_TIFFs"
    shutil.copytree(lib.tiffs / "OLD_TIFFs", alone)
    (lib.home / "list.csv").write_text(
        "Source,Destination,Mode,Direction,ExcludeFolders\n"
        f'"{lib.top}","{lib.top}",6,tiff2jxl,{own}\n"{alone}","{alone}",8,tiff2jxl,\n', "utf-8")
    d = lib.home / "app"
    d.mkdir()
    for f in Path(jxl_photo.__file__).parent.glob("jxl_*.py"):
        shutil.copy2(f, d)
    preset = {"last_input_dir": str(lib.top), "last_origin_format": "tiff", "last_dest_format": "jxl",
              "last_output_mode": 99, "last_workers": 2, "last_effort": 1, "last_distance": 0.05,
              "last_conversion_type": "jxl_tiff_encoder", "last_mode_config": {}, "last_expert_flags": "",
              "last_manifest_path": str(lib.home / "list.csv")}
    (d / ".jxl_tools_config.json").write_text(json.dumps({"presets": {"M": preset}}), "utf-8")
    env = dict(os.environ, JXLPHOTO_SETTINGS="", JXLPHOTO_LOG_DIR=str(lib.home / "_logs"), PYTHONUTF8="1",
               USERPROFILE=str(lib.home), HOME=str(lib.home))
    r = subprocess.run([sys.executable, str(d / "jxl_photo.py"), "--run-preset", "M"], env=env, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=300, check=False)
    assert r.returncode == 0, (r.stdout[-3000:], r.stderr[-2000:])
    assert [str(f.relative_to(lib.e)) for f in lib.e.rglob("*.jxl")] == [os.path.join("16B_JXL", "new.jxl")]
    assert [f.name for f in alone.glob("*.jxl")] == ["kept0.jxl"]

"""Round 130, question 1 as a choice (#1130): UNDATED_OTHER_SCENE /
--undated-other-scene {refuse,replace}. In a run that deletes its sources, a
file or an output that names no capture time, or a roll's, must be proven to be the
same photo (3.0.0-beta2; until then by its likeness): another one, and an edited one,
is refused (default) or written over and named. Rows u1 to u9 of the
table in the coder's report. Two different times are refused with either."""
import json
import re
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest
import tifffile

from _r130_helpers import (A, B, DELETE, FAST, HOSTILE, OLD, SCRIPTS, dry_then_real, env, holds,
                           load, needs_tools, pixels, refused_photos, run, scene, set_date,
                           summary, tag, write_jpeg, write_png, write_tiff)

ENC, DEC, TRANS, RECOMP = ("jxl_tiff_encoder", "jxl_tiff_decoder", "jxl_jpeg_transcoder",
                           "jxl_recompressor")
REPLACE = ("--undated-other-scene", "replace")
WAY_OUT = "Only if the photo that is there may go: --undated-other-scene replace"
GONE = "TO BE WRITTEN OVER"
ROLL = "2024:01:01 00:00:05"                    # in a tuple below: no camera wrote it
# name: (time of the archived photo, time of the new file, what the new file is)
STATES = {"u1 other": (None, None, "other"), "u1 same": (None, None, "same"),
          "u1 edited": (None, None, "edited"),
          "u2 other": (None, A, "other"), "u2 same": (None, A, "same"),
          "u2 edited": (None, A, "edited"),
          "u3 other": (A, None, "other"), "u3 same": (A, None, "same"),
          "u6 clock": (A, B, "edited"), "u6 other": (A, B, "other"),
          "u7 rolls": ((ROLL,), (ROLL,), "other"), "u7 edited": ((ROLL,), (B,), "edited")}
UNDATED = ["u1 edited", "u1 other", "u2 edited", "u2 other", "u3 other", "u7 rolls"]
ALWAYS = ["u6 other", "u7 edited"]              # two times: "replace" is not theirs
OTHERS = [n for n in UNDATED if STATES[n][2] == "other"]
PICTURE = {"other": 2, "same": 1, "edited": scene(1) ** 1.2}
WRITE = {"tif": write_tiff, "jpg": write_jpeg, "png": write_png}


def fast(script):
    return ("--effort", "1", "--workers", "2") if script == TRANS else FAST


def written_over(out):
    """The outputs a run names as written over, each with its source."""
    lines = out.splitlines()
    got = {}
    for i, line in enumerate(lines):
        m = re.search(r"\| WARNING \|     written over: (.+)$", line)
        if m:
            n = re.search(r"\| WARNING \|       <- (.+?) \((.+)\)$", lines[i + 1])
            got[m.group(1)] = n.groups()
    assert bool(got) == (GONE in out), out[-3000:]
    return got


def put(path, picture, taken, date=OLD, **how):
    """A tuple is a roll's time."""
    roll = isinstance(taken, tuple)
    return WRITE[path.suffix[1:]](path, picture, taken=taken[0] if roll else taken, date=date,
                                  shot=not roll, **how)


def new_files(d, ending, date=60):
    """The photos saved where the archived ones were; "edited" with other tones."""
    for name, (_old, taken, what) in STATES.items():
        # "same": the picture, in a file of other bytes.
        put(d / f"{name}.{ending}", PICTURE[what], taken, date,
            **({"compression": "zlib"} if ending == "tif" else {}))


def archived(tmp, script, ending, *args):
    """A folder of the first photos, their JXLs made and the files deleted."""
    d = tmp / HOSTILE / "a"
    for name, (old, _new, _same) in STATES.items():
        put(d / f"{name}.{ending}", 1, old)
    rc, out = run(tmp, script, d, "--mode", "8", *args, *DELETE, *fast(script))
    assert rc == 0 and not list(d.glob(f"*.{ending}")), out[-3000:]
    return d


def both_answers(tmp, script, d, ending, args, sync="--sync"):
    """Rows u1, u2, u3, u6: refuse, then replace, then the last one settled."""
    go = (script, d, "--mode", "8", *args, *DELETE, *fast(script))
    new_files(d, ending)
    rc, out = dry_then_real(tmp, *go, sync)
    left = sorted(str(d / f"{n}.{ending}") for n in [*UNDATED, *ALWAYS])
    assert rc == 1 and refused_photos(out) == left, out[-4000:]
    assert WAY_OUT in out and not written_over(out)
    assert "names no capture time" in out and "it names no capture time" in out
    assert out.index("Give ") < out.index(WAY_OUT)              # the last way out
    for name in STATES:
        assert holds(d / f"{name}.jxl") == 1, name
        assert (d / f"{name}.{ending}").exists() == (str(d / f"{name}.{ending}") in left), name

    rc, dry = run(tmp, *go, sync, *REPLACE, "--summary-json", "--dry-run")
    assert rc == 0 and all(holds(d / f"{n}.jxl") == 1 for n in UNDATED), dry[-3000:]
    rc, out = run(tmp, *go, sync, *REPLACE, "--summary-json")
    always = [str(d / f"{n}.{ending}") for n in ALWAYS]
    assert rc == 1 and refused_photos(out) == always, out[-4000:]
    for text in (dry, out):
        assert {k: v[0] for k, v in written_over(text).items()} == {
            str(d / f"{n}.jxl"): str(d / f"{n}.{ending}") for n in UNDATED}
        assert all("another photo of the same name, or this one edited" in v[1]
                   for v in written_over(text).values())
    assert all(holds(d / f"{n}.jxl") == 2 for n in OTHERS)
    assert sorted(str(p) for p in d.glob(f"*.{ending}")) == always
    assert WAY_OUT not in out and holds(d / "u6 other.jxl") == 1


# ------------------------------------------------ the rows, script by script

@needs_tools
@pytest.mark.parametrize("sync", ["--sync", "--overwrite"])
def test_the_encoder(tmp_path, sync):
    d = archived(tmp_path, ENC, "tif", "--distance", "0.1")
    both_answers(tmp_path, ENC, d, "tif", ("--distance", "0.1"), sync)
    # The exit code is unchanged where nothing else is refused.
    write_tiff(d / "u1 other.tif", 3, date=120)
    for n in ALWAYS:
        (d / f"{n}.tif").unlink()
    rc, out = run(tmp_path, ENC, d, "--mode", "8", sync, *REPLACE, *DELETE, *FAST)
    assert rc == 0 and len(written_over(out)) == 1 and holds(d / "u1 other.jxl") == 3


@needs_tools
@pytest.mark.parametrize("ending", ["jpg", "png"])
def test_the_transcoder(tmp_path, ending):
    args = ("--force-convert", "--distance", "0.1")
    d = archived(tmp_path, TRANS, ending, *args)
    both_answers(tmp_path, TRANS, d, ending, args)


@needs_tools
def test_the_transcoder_s_auto_mode(tmp_path):
    """Its PNGs are converted; a JPEG goes lossless, where the checksum guard
    refuses any other one with either answer."""
    d, made = tmp_path / HOSTILE / "a", tmp_path / HOSTILE / "made"
    go = (TRANS, d, made, "--mode", "2", "--sync", *DELETE, "--effort", "1")
    for n in (1, 2):
        write_png(d / "p.png", n, date=60 * n)
        write_jpeg(d / "j.jpg", n, date=60 * n)
        for answer in ((), REPLACE)[:n]:
            before = (made / "j.jxl").read_bytes() if n == 2 else None
            rc, out = run(tmp_path, *go, *answer)
            assert rc == n - 1, out[-3000:]
            if n == 2:
                assert (made / "j.jxl").read_bytes() == before and (d / "j.jpg").exists()
                assert (d / "p.png").exists() == (not answer)
                assert len(written_over(out)) == len(answer) // 2
    assert holds(made / "p.jxl") == 2


@needs_tools
@pytest.mark.parametrize("script", [DEC, RECOMP])
def test_the_decoder_and_the_recompressor(tmp_path, script):
    """Masters moved in where older ones, deleted since, gave the outputs."""
    d, made = tmp_path / HOSTILE / "m", {}
    for which in (0, 1):
        t = tmp_path / HOSTILE / "t"            # one path: one record for both
        for name, state in STATES.items():
            put(t / f"{name}.tif", PICTURE[state[2]] if which else 1, state[which])
        made[which] = tmp_path / HOSTILE / "made" / str(which)
        rc, out = run(tmp_path, ENC, t, made[which], "--mode", "2", "--distance", "0.1", *FAST)
        assert rc == 0, out[-3000:]
    small = tmp_path / HOSTILE / "small"
    go = ((script, d, "--mode", "8", "--no-preview") if script == DEC else
          (script, d, small, "--mode", "2", "--distance", "0.2", "--effort", "1", "--no-preflight"))
    go += ("--sync", "--workers", "2", *DELETE)
    out_of = (lambda n: d / f"{n}.tif") if script == DEC else (lambda n: small / f"{n}.jxl")
    shutil.copytree(made[0], d)
    rc, out = run(tmp_path, *go)
    assert rc == 0 and not list(d.glob("*.jxl")), out[-3000:]
    for p in made[1].glob("*.jxl"):
        shutil.copyfile(p, d / p.name)
        set_date(d / p.name, 60)
    rc, out = dry_then_real(tmp_path, *go)
    left = sorted(str(d / f"{n}.jxl") for n in [*UNDATED, *ALWAYS])
    assert rc == 1 and refused_photos(out) == left and WAY_OUT in out, out[-4000:]
    assert all(holds(out_of(n)) == 1 for n in STATES)
    assert sorted(str(p) for p in d.glob("*.jxl")) == left
    rc, out = run(tmp_path, *go, *REPLACE, "--summary-json")
    assert rc == 1 and refused_photos(out) == [str(d / f"{n}.jxl") for n in ALWAYS], out[-4000:]
    assert sorted(written_over(out)) == [str(out_of(n)) for n in UNDATED]
    assert all(holds(out_of(n)) == 2 for n in OTHERS) and holds(out_of("u6 other")) == 1


@needs_tools
def test_a_tiff_the_decoder_did_not_write_as_before(tmp_path):
    """No marker: the refusal it has always had, never "written over"."""
    d = tmp_path / HOSTILE / "m"
    write_tiff(d / "s.tif", 1)
    assert run(tmp_path, ENC, d, "--mode", "8", "--distance", "0.1", *FAST)[0] == 0
    write_tiff(d / "s.tif", 2)
    set_date(d / "s.jxl", 60)
    for answer in ((), REPLACE):
        rc, out = run(tmp_path, DEC, d, "--mode", "8", "--sync", *DELETE, *answer)
        assert "original TIFFs without this tool's marker" in out, out[-3000:]
        assert not written_over(out) and holds(d / "s.tif") == 2 and (d / "s.jxl").exists()


# ------------------------------------------------ what the switch leaves alone

@needs_tools
def test_the_owner_s_scans_that_got_a_time_since(tmp_path):
    """u2, the same picture: scans dated by the injector after they were
    archived go on, with nothing said about any of them."""
    d = tmp_path / HOSTILE / "rolls"
    for i in range(6):
        write_tiff(d / f"{i:04}.tif", i + 1)
    assert run(tmp_path, ENC, d, "--mode", "8", "--distance", "0.1", *FAST)[0] == 0
    for i in range(6):
        tag(d / f"{i:04}.tif", f"-ExifIFD:DateTimeOriginal=2024:01:0{i + 1} 10:00:00",
            "-IFD0:Make=NIKON", "-IFD0:Model=NIKON F3")
        set_date(d / f"{i:04}.tif", 60)
    rc, out = dry_then_real(tmp_path, ENC, d, "--mode", "8", "--sync", "--distance", "0.1",
                            *DELETE, *FAST)
    assert rc == 0 and not refused_photos(out) and not list(d.glob("*.tif")), out[-3000:]
    assert "| WARNING |" not in out and "| ERROR |" not in out, out[-3000:]
    assert load("jxl_photo_common")._jxl_says(d / "0002.jxl").moment == ("2024:01:03 10:00:00",
                                                                        None)


@needs_tools
def test_up_to_date_and_no_delete_as_before(tmp_path):
    """u4: an older date, never asked, with either answer. u5, a run without a delete: the JXLs
    remember that their originals were deleted (3.0.0-beta2; until then it asked nothing)."""
    d = archived(tmp_path, ENC, "tif", "--distance", "0.1")
    timed = ("u6 clock", *ALWAYS)
    for n in timed:
        (d / f"{n}.jxl").unlink()
    keep = [n for n in STATES if n not in timed]
    go = (ENC, d, "--mode", "8", "--sync", "--distance", "0.1", *FAST, "--summary-json")
    for answer in ((), REPLACE):
        new_files(d, "tif", date=OLD)
        for n in timed:
            (d / f"{n}.tif").unlink()
        for more in ((), DELETE, (*DELETE, "--delete-skipped")):
            rc, out = run(tmp_path, *go, *answer, *more)
            s = summary(out)
            assert rc == 0 and s["skipped"] == len(keep) and not written_over(out), out[-3000:]
            assert "comparing the pictures" not in out
            assert all((d / f"{n}.tif").exists() and holds(d / f"{n}.jxl") == 1 for n in keep)
    new_files(d, "tif")
    for n in timed:
        (d / f"{n}.tif").unlink()
    rc, out = run(tmp_path, *go)
    assert rc == 1 and refused_photos(out) == sorted(str(d / f"{n}.tif") for n in UNDATED if n not in timed)
    new_files(d, "tif", date=120)
    for n in timed:
        (d / f"{n}.tif").unlink()
    rc, out = run(tmp_path, *go, *REPLACE)
    assert rc == 0 and sorted(written_over(out)) == [str(d / f"{n}.jxl") for n in UNDATED if n not in timed]
    # Their originals are there again: from here on nothing is asked.
    new_files(d, "tif", date=240)
    for n in timed:
        (d / f"{n}.tif").unlink()
    rc, out = run(tmp_path, *go)
    assert rc == 0 and not written_over(out) and "comparing the pictures" not in out
    assert "Undated photos" not in out
    assert all(holds(d / f"{n}.jxl") == 2 for n in OTHERS)


@needs_tools
def test_a_record_of_another_path_is_the_guard_s(tmp_path):
    """u9: two folders into one, one of the two dated: refused by the record,
    with either answer."""
    lib, out_dir = tmp_path / HOSTILE / "lib", tmp_path / HOSTILE / "all"
    write_tiff(lib / "A" / "0001.tif", 1)
    write_tiff(lib / "B" / "0001.tif", 2, taken=A, date=60)
    go = ("--mode", "2", "--sync", "--distance", "0.1", *DELETE, *FAST)
    assert run(tmp_path, ENC, lib / "A", out_dir, *go)[0] == 0
    for answer in ((), REPLACE):
        rc, out = run(tmp_path, ENC, lib / "B", out_dir, *go, *answer)
        assert rc == 1 and "REFUSING 1 file(s)" in out and not written_over(out), out[-3000:]
        assert holds(out_dir / "0001.jxl") == 1 and (lib / "B" / "0001.tif").exists()


def _find(cases, moments, theirs, proofs, **kw):
    """_find_other_photos over made-up answers: why nothing is proven, or None."""
    com = load("jxl_photo_common")
    enc = load(ENC)
    return com._find_other_photos(
        enc._G, [com._OutputCase(k, f"{k}.tif", out, skip, None) for k, out, skip in cases],
        lambda c: moments.get(c.key, []),
        lambda c: com._JxlSays(theirs.get(c.out), (), None, None),
        scene=lambda c: 1 / 0, proof=lambda c: proofs[c.out], **kw)[0]


def test_two_different_times_come_first():
    """u8: a TIFF of several pages. One page's JXL names another time and
    shows another scene, the other names none: no "replace" of the user's,
    whichever page is compared first."""
    other = "neither its bytes nor its picture"
    cases = [("t", "p0", False), ("t", "p1", False), ("t", "p2", False)]
    for at in ("p0", "p1", "p2"):
        got = _find(cases, {"t": [(A, None)]}, {at: (B, None)}, dict.fromkeys(("p0", "p1", "p2"),
                                                                            other), deleting=True)
        assert got["t"].out == at and not got["t"].undated
    got = _find(cases, {"t": [(A, None)]}, {}, {"p0": None, "p1": None, "p2": other}, deleting=True)
    assert got["t"].out == "p2" and got["t"].undated and got["t"].more == ()
    # Every page that is not proven is kept, whichever answers first.
    got = _find(cases, {"t": [(A, None)]}, {}, {"p0": other, "p1": None, "p2": other}, deleting=True)
    assert (got["t"].out, got["t"].more, got["t"].undated) == ("p0", ("p2",), True)
    assert not _find(cases, {"t": [(A, None)]}, {}, dict.fromkeys(("p0", "p1", "p2"), other))


@needs_tools
def test_every_page_written_over_is_named(tmp_path):
    """Round 131 (the re-check of dev5, minor 3): a scan of three pictures, its
    first two another scene since. The log named one JXL for the TIFF."""
    d = tmp_path / HOSTILE / "a"

    def three(first, second, date):
        d.mkdir(parents=True, exist_ok=True)
        with tifffile.TiffWriter(str(d / "0001.tif")) as w:
            for i in (first, second, 5):
                w.write(pixels(scene(i)), photometric="rgb", software="VueScan", metadata=None)
        set_date(d / "0001.tif", date)
    go = (ENC, d, "--mode", "8", "--sync", "--distance", "0.1", *DELETE, *FAST)
    three(1, 2, OLD)
    rc, out = run(tmp_path, *go)
    jxls = sorted(p.name for p in d.glob("*.jxl"))
    assert rc == 0 and len(jxls) == 3 and not list(d.glob("*.tif")), out[-3000:]
    three(3, 4, 60)
    for more in (("--dry-run",), ()):
        rc, out = run(tmp_path, *go, *REPLACE, *more)
        assert rc == 0 and "2 existing output(s) that are not proven to hold" in out, out[-3000:]
        assert sorted(written_over(out)) == [str(d / n) for n in jxls[:2]]
        assert {v[0] for v in written_over(out).values()} == {str(d / "0001.tif")}
    assert [holds(d / n, (1, 2, 3, 4, 5)) for n in jxls] == [3, 4, 5]


# ------------------------------------------------ the setting

@needs_tools
def test_the_top_of_the_script_and_the_settings_file(tmp_path):
    """The script's own value counts and the flag wins over it; another word
    is exit 2; the settings file cannot change it."""
    tree = tmp_path / "scripts"
    tree.mkdir()
    for p in SCRIPTS.glob("jxl_*.py"):
        shutil.copyfile(p, tree / p.name)
    text = (tree / f"{ENC}.py").read_text(encoding="utf-8")
    line = '\nUNDATED_OTHER_SCENE = "refuse"\n'
    assert text.count(line) == 1

    def go(value, *args, settings=""):
        (tree / f"{ENC}.py").write_text(text.replace(line, f"\nUNDATED_OTHER_SCENE = {value!r}\n"),
                                        encoding="utf-8")
        write_tiff(d / "s.tif", 2, date=60)
        r = subprocess.run([sys.executable, str(tree / f"{ENC}.py"), str(d), "--mode", "8",
                            "--sync", "--distance", "0.1", "--dry-run", *DELETE, *FAST, *args],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env={**env(tmp_path), "JXLPHOTO_SETTINGS": str(settings)})
        return r.returncode, r.stdout + r.stderr

    d = tmp_path / HOSTILE / "a"
    write_tiff(d / "s.tif", 1)
    assert run(tmp_path, ENC, d, "--mode", "8", "--distance", "0.1", *DELETE, *FAST)[0] == 0
    assert WAY_OUT in go("refuse")[1]
    out = go("replace")[1]
    assert written_over(out) and "Undated photos: an existing output" in out
    out = go("replace", "--undated-other-scene", "refuse")[1]
    assert WAY_OUT in out and not written_over(out)
    rc, out = go("yes")
    assert rc == 2 and "UNDATED_OTHER_SCENE = 'yes': use 'refuse' or 'replace'" in out
    f = tmp_path / "settings.json"
    f.write_text(json.dumps({ENC: {"UNDATED_OTHER_SCENE": "replace"}}), encoding="utf-8")
    out = go("refuse", settings=f)[1]
    assert WAY_OUT in out and not written_over(out)
    assert "UNDATED_OTHER_SCENE is a safety setting" in out


@pytest.mark.parametrize("script", [ENC, DEC, TRANS, RECOMP])
def test_each_script_has_it_and_no_run_leaves_it_behind(script):
    mod = load(script)
    com = load("jxl_photo_common")
    assert mod.UNDATED_OTHER_SCENE == "refuse"
    assert "UNDATED_OTHER_SCENE" in mod._OVERLAY_SAFETY_SETTINGS
    assert "UNDATED_OTHER_SCENE" in (mod._RUN_ASSIGNABLE if script == DEC else mod._RUN_DEFAULTS)
    g = com.Script({"UNDATED_OTHER_SCENE": "refuse"})
    com._set_undated(g, None, SimpleNamespace(undated_other_scene="replace"))
    assert g.UNDATED_OTHER_SCENE == "replace"


def test_every_written_over_photo_is_named():
    """No "... and 20 more": afterwards the log is all that is left of them."""
    com = load("jxl_photo_common")
    lines = []
    log = SimpleNamespace(warning=lines.append, error=lines.append)
    g = com.Script({"UNDATED_OTHER_SCENE": "replace", "logger": log})
    other = {f"{i}.tif": com._OtherPhoto(f"{i}.jxl", "why", True) for i in range(40)}
    assert com._say_other_photos(g, other, "{n}", "", "") == {}
    assert sum("written over: " in x for x in lines) == 40


# ------------------------------------------------ the pictures of this file

def test_the_two_photos_are_two_scenes():
    com = load("jxl_photo_common")
    assert com._other_scene_why(lambda: pixels(scene(1)), lambda: pixels(scene(2)))[1]

"""3.0.0-beta2: whose is the output that is there, before a photo is skipped?

A second roll 0001... into the folder of the first one, no capture time in either: its
files were "up to date", exit 0, never archived. A renamed folder looks the same by its
records. One file a folder tells the two apart (_settle_skips): the renamed folder stays
quiet, one line; every file of the other one is named, exit 1, dry and real run alike."""
import os
import subprocess
import sys

import numpy as np
import pytest

pytest.importorskip("tifffile")
import tifffile
from _kept_bytecode import RUN
from _r130_helpers import (
    FAST,
    HOSTILE,
    OLD,
    OTHER_PHOTO,
    SCRIPTS,
    A,
    B,
    dry_then_real,
    env,
    holds,
    load,
    needs_tools,
    pixels,
    refused_photos,
    run,
    scene,
    set_date,
    summary,
    tag,
    write_jpeg,
    write_png,
    write_tiff,
)

from gui import routine

ENC, DEC, TRA, REC = ("jxl_tiff_encoder", "jxl_tiff_decoder", "jxl_jpeg_transcoder",
                      "jxl_recompressor")
com = load("jxl_photo_common")
COUNTS = ELSEWHERE, SAME, BY_NAME, NOT_READ = (
    "Up to date, the output records another folder", "Up to date, another folder, and compared: the same photo",
    "Up to date by name only", "Up to date, the output's record could not be read")
UNTOLD = "Up to date, another folder, and not to be compared"
LINES = ("records another folder", "compared with the packed JPEG", BY_NAME, NOT_READ)
REC_GO = ("--mode", "2", "--sync", "--distance", "1", "--effort", "1", "--no-preflight",
          "--on-scan", "convert")
OUT_OF = ("--mode", "2", "--sync", "--force-convert", "--decode", "--format", "jpeg")
# What is made of what: how the sources are written, how they become masters, the run.
WAYS = {
    "tiff": (ENC, write_tiff, "tif", None, ("--mode", "2", "--sync", *FAST)),
    "png": (TRA, write_png, "png", None, ("--mode", "2", "--sync", "--force-convert")),
    "jpeg converted": (TRA, write_jpeg, "jpg", None, ("--mode", "2", "--sync", "--force-convert")),
    "jpeg packed": (TRA, write_jpeg, "jpg", None, ("--mode", "2", "--sync", "--force-transcode")),
    "recompressed": (REC, write_tiff, "tif", (ENC, *FAST), REC_GO),
    "packed copied": (REC, write_jpeg, "jpg", (TRA, "--force-transcode"), REC_GO),
    "exported": (TRA, write_tiff, "tif", (ENC, *FAST), OUT_OF),
    "packed brought back": (TRA, write_jpeg, "jpg", (TRA, "--force-transcode"),
                            ("--mode", "2", "--sync", "--force-transcode", "--decode")),
}


def look(folder):
    return {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in folder.rglob("*") if p.is_file()
            and p.name != "jxlphoto_not_perfect.txt"}


def counts(out):
    return [summary(out)["extras"].get(k, 0) for k in COUNTS]


def said(out):
    return [ln for ln in out.split("\n") if any(w in ln for w in LINES) and "##JXLSUM##" not in ln]


def lay(tmp, way, folder, photos, **how):
    """The sources of one way in `folder`: {name: photo}. Returns their folder."""
    _script, write, end, master, _go = WAYS[way]
    d = tmp / HOSTILE / ("pictures" if master else "in") / folder
    for name, n in photos.items():
        write(d / f"{name}.{end}", n, **how)
    if master:
        made = tmp / HOSTILE / "in" / folder
        assert run(tmp, master[0], d, made, "--mode", "2", *master[1:])[0] == 0
        for f in made.glob("*.jxl"):
            set_date(f, OLD)
        return made
    return d


@needs_tools
@pytest.mark.parametrize("way", WAYS)
def test_another_roll_is_named_and_a_renamed_folder_is_quiet(tmp_path, way):
    script, *_, go = WAYS[way]
    out = tmp_path / HOSTILE / "out"
    a, b = lay(tmp_path, way, "roll A", {"0001": 1}), lay(tmp_path, way, "roll B", {"0001": 2})
    assert run(tmp_path, script, a, out, *go)[0] == 0
    was = look(out)
    # A neighbour: nothing in doubt, nothing said (a packed JPEG names nobody, by design).
    rc, text = dry_then_real(tmp_path, script, a, out, *go)
    assert rc == 0 and counts(text) == [0, 0, 0, 0], text[-3000:]
    assert len(said(text)) == int("packed" in way)
    rc, text = dry_then_real(tmp_path, script, b, out, *go)
    (src,) = b.glob("0001.*")
    assert rc == 1 and refused_photos(text) == [str(src)], text[-3000:]
    (why,) = [e["reason"] for e in summary(text)["not_perfect"]]
    assert "another photo of the same name, or this one edited since" in why
    assert routine._OTHERS.search(why) and not routine._ONLY_COPY.search(why)
    assert "--no-overwrite-guard" not in text and "--undated-other-scene" not in text
    assert counts(text) == [0, 0, 0, 0] and look(out) == was
    a = a.rename(a.with_name("renamed"))
    rc, text = dry_then_real(tmp_path, script, a, out, *go)
    assert rc == 0 and look(out) == was and len(said(text)) <= 1, text[-3000:]
    # (A recompressed copy carries its master's record: another folder is no doubt there.)
    assert counts(text) == [int("packed" not in way and way != "recompressed")] * 2 + [0, 0]
    assert len(said(text)) == int(way != "recompressed")


@needs_tools
def test_the_decoder_names_it_as_before_and_tells_a_renamed_folder(tmp_path):
    """It names each TIFF of another JXL in any case and ends with 0. New: whether it is a
    renamed folder."""
    out, go = tmp_path / HOSTILE / "out", ("--mode", "2", "--sync")
    a, b = (lay(tmp_path, "exported", f"roll {n}", {"0001": n}) for n in (1, 2))
    assert run(tmp_path, DEC, a, out, *go)[0] == 0
    was = look(out)
    for d, told in ((a, [0, 0, 0, 0]), (b, [0, 0, 0, 0]), (a, [1, 1, 0, 0])):
        if told[0]:
            d = d.rename(d.with_name("renamed"))
        for dry in (("--dry-run",), ()):
            rc, text = run(tmp_path, DEC, d, out, *go, *dry, "--summary-json")
            assert rc == 0 and counts(text) == told and look(out) == was, text[-3000:]
            named = [e["file"] for e in summary(text)["not_perfect"]]
            assert named == ([] if d == a else [str(d / "0001.jxl")])
            assert len(said(text)) == told[0]
    rc, text = run(tmp_path, DEC, d, out, *go, "--provenance", "content", "--summary-json")
    assert rc == 0 and not summary(text)["not_perfect"] and summary(text)["skipped"] == 1


@needs_tools
@pytest.mark.parametrize("way", ["tiff", "jpeg converted", "recompressed"])
def test_two_versions_of_one_shot(tmp_path, way):
    """The same capture time, by a camera: the second version has no output either."""
    script, *_, go = WAYS[way]
    out = tmp_path / HOSTILE / "out"
    colour = lay(tmp_path, way, "colour", {"0001": 1}, taken=A)
    grey = lay(tmp_path, way, "grey", {
        "0001": np.repeat(scene(1).mean(-1, keepdims=True), 3, -1)}, taken=A)
    assert run(tmp_path, script, colour, out, *go)[0] == 0
    rc, text = dry_then_real(tmp_path, script, grey, out, *go)
    assert rc == 1 and len(refused_photos(text)) == 1 and holds(next(out.glob("0001.*"))) == 1


@needs_tools
def test_a_renamed_folder_with_another_picture_under_an_old_date(tmp_path):
    """Its smallest file is the probe, and it is another photo: every file is compared, that
    one is named, the rest stays skipped. The rows beside it: a rewrite that kept its
    date is the same photo."""
    d = tmp_path / HOSTILE / "a"
    for n in range(1, 7):
        write_tiff(d / f"000{n}.tif", n)
    go = ("--mode", "8", "--sync", "--distance", "0.1", *FAST)
    assert run(tmp_path, ENC, d, *go)[0] == 0
    d = d.rename(d.with_name("b"))
    write_tiff(d / "0004.tif", scene(9)[::2, ::2])
    write_tiff(d / "0002.tif", 2, compression="zlib")
    tag(d / "0002.tif", "-P", "-XMP-dc:Title=x")
    rc, out = dry_then_real(tmp_path, ENC, d, *go)
    assert rc == 1 and refused_photos(out) == [str(d / "0004.tif")], out[-3000:]
    assert counts(out) == [5, 5, 0, 0] and summary(out)["skipped"] == 5
    assert "5 more file(s) are compared" in out
    # The way out it names, followed.
    (d / "0004.tif").rename(d / "0004 b.tif")
    rc, out = dry_then_real(tmp_path, ENC, d, *go)
    assert rc == 0 and holds(d / "0004.jxl") == 3 or holds(d / "0004.jxl", (4, 9)) == 4


@needs_tools
def test_what_a_probe_never_does(tmp_path):
    """Neighbours, the same before and after: --overwrite is the guard's, a delete asks its
    own proof, two pages are one TIFF."""
    lib, out = tmp_path / HOSTILE / "lib", tmp_path / HOSTILE / "out"
    for n, roll in ((1, "roll A"), (2, "roll B")):
        write_tiff(lib / roll / "0001.tif", n)
        with tifffile.TiffWriter(str(lib / roll / "two.tif")) as w:
            for page in (n, n + 2):
                w.write(pixels(scene(page)), photometric="rgb", metadata=None)
        set_date(lib / roll / "two.tif", OLD)
    go = ("--mode", "2", "--distance", "0.1", *FAST)
    assert run(tmp_path, ENC, lib / "roll A", out, *go)[0] == 0
    was = look(out)
    rc, text = run(tmp_path, ENC, lib / "roll B", out, *go, "--overwrite")
    assert rc == 1 and "REFUSING" in text and OTHER_PHOTO not in text and look(out) == was
    rc, text = dry_then_real(tmp_path, ENC, lib / "roll B", out, *go, "--sync")
    assert rc == 1 and refused_photos(text) == [str(lib / "roll B" / f) for f in ("0001.tif", "two.tif")]
    a = (lib / "roll A").rename(lib / "renamed")
    rc, text = run(tmp_path, ENC, a, out, *go, "--sync", "--delete-source", "--delete-skipped",
                   "--delete-confirm-off")
    assert len(list(a.glob("*.tif"))) == 2 and look(out) == was, text[-3000:]
    # (Such a run wants a proof of every output that is there and names what has none.)
    assert "REFUSING 2 file(s)" in text and not said(text)


@needs_tools
def test_the_recompressor_asks_nothing_where_its_strict_guard_asks_all(tmp_path):
    """A run that deletes and drops the folders: the guard wants a proof of every output."""
    out, go = tmp_path / HOSTILE / "out", ("--mode", "2", "--distance", "1", "--effort", "1", "--no-preflight",
                                          "--on-scan", "convert", "--sync")
    d = lay(tmp_path, "packed copied", "a", {"0001": 1})
    assert run(tmp_path, REC, d, out, *go)[0] == 0
    d = d.rename(d.with_name("renamed"))
    assert len(said(run(tmp_path, REC, d, out, *go)[1])) == 1
    _rc, text = run(tmp_path, REC, d, out, *go, "--dry-run", "--delete-source", "--delete-skipped", "--delete-confirm-off")
    assert not said(text) and "0001.jxl" in text, text[-3000:]


@needs_tools
def test_a_smaller_export_without_a_record_is_no_doubt(tmp_path):
    """It has none by design, only the mark of a copy: not "skipped by name alone"."""
    d = lay(tmp_path, "exported", "a", {"0001": 1})
    go = (TRA, d, tmp_path / HOSTILE / "small", *OUT_OF, "--resize-long", "120")
    assert run(tmp_path, *go)[0] == 0
    rc, text = dry_then_real(tmp_path, *go)
    assert rc == 0 and counts(text) == [0, 0, 0, 0] and summary(text)["skipped"] == 1, text[-3000:]


@needs_tools
def test_an_export_beside_its_master_in_a_renamed_folder(tmp_path):
    """foto.jpg was exported from the foto.jxl of foto.tif: a copy, never another photo;
    neither is a decode to 8 bits."""
    d = tmp_path / HOSTILE / "a"
    write_tiff(d / "x.tif", 1)
    assert run(tmp_path, ENC, d, "--mode", "8", *FAST)[0] == 0
    assert run(tmp_path, TRA, d, "--mode", "8", "--force-convert", "--decode", "--format", "jpeg")[0] == 0
    d = d.rename(d.with_name("b"))
    set_date(d / "x.jpg", OLD)
    rc, out = dry_then_real(tmp_path, TRA, d, "--mode", "8", "--sync", "--force-convert")
    assert rc == 0 and counts(out) == [1, 0, 0, 0], out[-3000:]
    (d / "x.tif").unlink()
    assert run(tmp_path, DEC, d, "--mode", "8", "--depth", "8")[0] == 0
    set_date(d / "x.tif", OLD)
    rc, out = dry_then_real(tmp_path, ENC, d, "--mode", "8", "--sync", *FAST)
    assert rc == 0 and counts(out) == [1, 0, 0, 0], out[-3000:]


@needs_tools
@pytest.mark.parametrize("way", ["tiff", "jpeg converted", "jpeg packed"])
def test_an_export_with_its_origin_written_into_it_is_no_copy_of_ours(tmp_path, way):
    """photo-origin-tag writes jxlphoto-origin into the user's own exports. Taken for a file
    this toolkit made, a second roll of them was silent again; so was the rule that a JXL
    made from foto.jpg is not foto.tif's."""
    script, _write, end, _m, go = WAYS[way]
    out = tmp_path / HOSTILE / "out"
    a, b = (lay(tmp_path, way, f"roll {n}", {"0001": n}) for n in (1, 2))
    for d in (a, b):
        tag(d / f"0001.{end}", "-P", "-XMP-dc:Relation=jxlphoto-origin:jpeg")
    assert run(tmp_path, script, a, out, *go)[0] == 0
    rc, text = dry_then_real(tmp_path, script, b, out, *go)
    assert rc == 1 and refused_photos(text) == [str(b / f"0001.{end}")], text[-3000:]
    if way == "jpeg converted":
        write_tiff(a / "0001.tif", 1)
        tag(a / "0001.tif", "-P", "-XMP-dc:Relation=jxlphoto-origin:jpeg")
        (out / "0001.jxl").replace(a / "0001.jxl")
        rc, text = dry_then_real(tmp_path, ENC, a, "--mode", "8", "--sync", *FAST)
        assert rc == 1 and "made from 0001.jpg" in text, text[-3000:]


@needs_tools
@pytest.mark.parametrize("way", ["tiff", "jpeg converted", "jpeg packed", "recompressed", "exported", "decoded"])
def test_every_way_out_that_the_refusal_names(tmp_path, way):
    """Another name, the output moved, another output folder: each followed once. Then both photos are there."""
    script, _w, _e, _m, go = WAYS["exported" if way == "decoded" else way]
    script, go = (DEC, ("--mode", "2", "--sync")) if way == "decoded" else (script, go)
    said_ = {DEC: "move that TIFF to another folder", TRA: "move that J", REC: "move the output to another folder", ENC: "move that JXL to another folder"}[script]
    for n, step in enumerate(("name", "move", "folder")):
        top = f"{n} {step}"
        out, elsewhere = tmp_path / HOSTILE / top / "out", tmp_path / HOSTILE / top / "moved"
        a, b = (lay(tmp_path, "exported" if way == "decoded" else way, f"{top} roll {k}", {"0001": k}, **({"taken": t} if way == "decoded" else {})) for k, t in ((1, A), (2, B)))
        assert run(tmp_path, script, a, out, *go)[0] == 0
        (made,), was = out.glob("0001.*"), look(out)
        rc, text = dry_then_real(tmp_path, script, b, out, *go)
        assert rc == 1 and look(out) == was, text[-3000:]
        assert "another name, " in text and said_ in text and "choose another output" in text, text[-3000:]
        (src,) = b.glob("0001.*")
        if step == "name":
            src.rename(src.with_name("0001 b" + src.suffix))
        elif step == "move":
            elsewhere.mkdir()
            made.rename(elsewhere / made.name)
        rc, text = dry_then_real(tmp_path, script, b, *((tmp_path / HOSTILE / top / "out 2",) if step == "folder" else (out,)), *go)
        new = [f for f in (tmp_path / HOSTILE / top).rglob("0001*") if f.suffix == made.suffix]
        assert rc == 0 and len(new) == 2 and summary(text)["ok"] == 1, (step, text[-3000:])


# ------------------------------------------------ what says nothing, and what cannot be read

@needs_tools
def test_by_name_only_and_not_read(tmp_path):
    d = tmp_path / HOSTILE / "a"
    for name, how in (("scan", {}), ("camera", {"taken": A}), ("cut", {}), ("fine", {})):
        write_tiff(d / f"{name}.tif", 1, **how)
    go = (d, "--mode", "8", "--sync", *FAST)
    assert run(tmp_path, ENC, *go)[0] == 0
    for name in ("scan", "camera"):                 # as of an older version
        tag(d / f"{name}.jxl", "-XMP-dc:Relation=")
    b = bytearray((d / "cut.jxl").read_bytes())     # its XMP box runs past the end
    at = b.index(b"xml ")
    b[at - 4:at] = (len(b) * 2).to_bytes(4, "big")
    (d / "cut.jxl").write_bytes(b)
    for f in d.glob("*.jxl"):
        set_date(f, 0)
    rc, out = dry_then_real(tmp_path, ENC, *go)
    assert rc == 0 and counts(out) == [0, 0, 1, 1], out[-3000:]
    assert [ln for ln in said(out) if "WARNING" in ln] == []
    write_tiff(d / "new.tif", 2)                    # a second roll has new names as well
    rc, out = dry_then_real(tmp_path, ENC, *go)
    (line,) = [ln for ln in said(out) if "WARNING" in ln]
    assert rc == 0 and f"{BY_NAME}: 1 TIFF(s)" in line and "1 of them lie in a folder" in line


@needs_tools
def test_a_packed_jpeg_is_told_by_its_line_and_by_its_picture(tmp_path):
    """The line of checksums.md5 speaks of a name: the JPEG there can be another by now."""
    d = tmp_path / HOSTILE / "a"
    for name in ("fine", "tagged", "stale", "no line"):
        write_jpeg(d / f"{name}.jpg", 1)
    write_jpeg(d / "camera.jpg", 1, taken=A)
    go = (d, "--mode", "8", "--sync", "--force-transcode")
    assert run(tmp_path, TRA, *go)[0] == 0
    tag(d / "tagged.jpg", "-P", "-XMP-xmp:Rating=4")
    write_jpeg(tmp_path / "s" / "stale.jpg", 2)
    assert run(tmp_path, TRA, tmp_path / "s", "--mode", "8", "--force-transcode")[0] == 0
    os.replace(tmp_path / "s" / "stale.jxl", d / "stale.jxl")
    sums = d / "checksums.md5"
    sums.write_text("".join(ln for ln in sums.read_text("utf-8").splitlines(True)
                            if "no line" not in ln), "utf-8")
    # "stale": JPEG and line agree, but another JXL lies there.
    rc, out = dry_then_real(tmp_path, TRA, *go)
    assert rc == 1 and refused_photos(out) == [str(d / "stale.jpg")], out[-3000:]
    assert counts(out) == [0, 0, 1, 0] and "2 file(s) without a capture time compared" in out


@needs_tools
def test_the_restamp_never_advises_to_write_over_another_photo(tmp_path):
    """PRF-22: with the guard off, the JXL of roll A was gone."""
    lib, out = tmp_path / HOSTILE / "lib", tmp_path / HOSTILE / "out"
    write_tiff(lib / "a" / "0001.tif", 1)
    write_tiff(lib / "b" / "0001.tif", 2)
    assert run(tmp_path, ENC, lib / "a", out, "--mode", "2", *FAST)[0] == 0
    rc, text = run(tmp_path, ENC, lib / "b", out, "--mode", "2", "--restamp-moved")
    assert rc == 0 and "NOT restamped" in text and "content differs" in text
    assert "--no-overwrite-guard" not in text and "give the TIFF another name" in text


# ------------------------------------------------ what it reads

COUNTED = """
import sys
sys.path.insert(0, {scripts!r})
import jxl_photo_common as c
def count(name):
    real = getattr(c, name)
    def f(*a, **k):
        print("##READ", name, a[-1], flush=True)
        return real(*a, **k)
    setattr(c, name, f)
for n in ("_file_digest_cached", "md5_of_file", "_scene_copy", "_jbrd_box_state"):
    count(n)
sys.argv = sys.argv[1:]
run_script(sys.argv[0])
"""


def reads(tmp, script, *args):
    """What one run reads beside what it read before: whole files, pictures, boxes."""
    f = tmp / "counted.py"
    f.write_text(RUN + COUNTED.format(scripts=str(SCRIPTS)), "utf-8")
    r = subprocess.run([sys.executable, str(f), str(SCRIPTS / f"{script}.py"), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=env(tmp), stdin=subprocess.DEVNULL, check=False)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]
    return [ln.split()[1] for ln in r.stdout.split("\n") if ln.startswith("##READ")]


@needs_tools
@pytest.mark.parametrize("script, write, end, go", [
    (ENC, write_tiff, "tif", ("--mode", "8", "--sync", *FAST)),
    (TRA, write_jpeg, "jpg", ("--mode", "8", "--sync", "--force-convert")),
    (TRA, write_jpeg, "jpg", ("--mode", "8", "--sync", "--force-transcode"))],
    ids=["tiff", "jpeg", "packed"])
def test_a_library_without_a_doubt_reads_nothing_more(tmp_path, script, write, end, go):
    """Its records name it, or a camera wrote one time in both. Then the renamed folder: one
    file is read, not five."""
    d = tmp_path / HOSTILE / "a"
    packed = "--force-transcode" in go
    for n in range(1, 6):
        write(d / f"{n}.{end}", n, **({"taken": A} if packed else {}))
    assert run(tmp_path, script, d, *go)[0] == 0
    assert set(reads(tmp_path, script, d, *go)) <= {"_jbrd_box_state"} and (
        script == TRA or not reads(tmp_path, script, d, *go))
    d = d.rename(d.with_name("b"))
    assert [r for r in reads(tmp_path, script, d, *go) if r != "_jbrd_box_state"] == (
        [] if packed else ["_file_digest_cached"])


def settle(folders, answer, new_in=(), copies=(), packed=()):
    """_settle_skips over {folder: number of files}, without a file. (asked, other, counts)"""
    asked = []

    def same(c):
        asked.append(c.key)
        return answer(c.key)
    skips = [com._Skip(com._OutputCase(f"{d}/{n}.tif", f"{d}/{n}.tif", f"out/{d}/{n}.jxl", True, 0),
                       "nothing" if d in packed else "elsewhere", False, False)
             for d, many in folders.items() for n in range(many)]
    other, state = {}, {}
    n = com._settle_skips(load(ENC)._G, skips, other, same, lambda c, _said: c.key in copies,
                          state, new_in=new_in, packed=lambda c: "line")
    assert state == n
    return asked, other, n


def test_how_many_are_asked():
    of = lambda keys: sorted({k.split("/")[0] for k in keys})
    folders = {f"f{i:02}": 5 for i in range(30)}
    asked, other, n = settle(folders, lambda k: True)
    assert len(asked) == com._PROBE_FOLDERS == 12 and not other and n["left"] == 18
    assert n[ELSEWHERE] == 150 and n[SAME] == 12
    # The folder that has new photos too comes first, then the larger ones.
    asked, other, n = settle({**folders, "large": 9}, lambda k: not k.startswith("f29/"), ["f29"])
    assert len(asked) == 12 + 4 and sorted(other) == [f"f29/{i}.tif" for i in range(5)]
    assert "large" in of(asked) and n[ELSEWHERE] == 154
    # A record that names another folder is a sign; packed JPEGs without a time wait.
    asked, _other, n = settle({**folders, "x": 2}, lambda k: True, packed=set(folders))
    assert "x" in of(asked) and n[ELSEWHERE] == n[SAME] == 2 and n["packed"] == 11
    # Few files are asked whole; one that cannot be told gives its turn to the next, twice.
    assert len(settle({"a": 3}, lambda k: True)[0]) == 3
    assert len(settle({"a": 9}, lambda k: None)[0]) == com._PROBE_TRIES == 3
    asked, other, _n = settle({"a": 9}, lambda k: None if k == "a/0.tif" else False)
    assert len(asked) == 9 and len(other) == 8

    def broken(_k):
        raise OSError("gone")
    assert not settle({"a": 9}, broken)[1]          # "cannot tell" refuses nobody
    # A copy that lies beside its master is no witness for the folder.
    asked, other, _n = settle({"a": 5}, lambda k: False, copies=("a/0.tif", "a/1.tif"))
    assert sorted(other) == [f"a/{i}.tif" for i in (2, 3, 4)] and len(asked) == 3


def test_what_nobody_could_tell_is_counted_apart():
    """One folder compared, one that could not be: "compared, the same, nothing to do" holds for
    the first alone. A folder beyond the twelve was not asked: it is no doubt, unless none was told."""
    def told(folders, answer):
        n = settle(folders, answer)[2]
        return n[ELSEWHERE], n[SAME], n[UNTOLD]
    dim = lambda k: None if k.startswith("d") else True
    assert told({"a": 9, "d": 5}, dim) == (14, 1, 5) and told({"a": 9, "b": 2}, dim) == (11, 3, 0)
    assert told({"d": 9}, dim) == (9, 0, 9) == told({"d": 9}, lambda k: 1 / 0)
    assert told({f"a{n:02}": 9 for n in range(20)}, dim) == (180, 12, 0)
    assert told({**{f"a{n:02}": 9 for n in range(11)}, "d": 20, "z": 4}, dim) == (123, 11, 20)
    assert told({f"d{n:02}": 9 for n in range(20)}, dim) == (180, 0, 180)
    assert told({"a": 9, "d": 5}, lambda k: None if k.startswith("d") else k == "a/3.tif") == (6, 1, 5)


def test_the_decoder_compares_no_whole_folder():
    """It refuses nothing for it, so one file is all it reads; the others are named elsewhere."""
    asked, skips = [], [com._Skip(com._OutputCase(f"{d}/{n}", f"{d}/{n}.jxl", f"out/{d}/{n}.tif", True, 0), "elsewhere", False, False)
                        for d in "ab" for n in range(9)]
    for whole, reads, want in ((True, 1 + 9, (9, 1, 0)), (False, 2, (9, 1, 0))):
        asked.clear()
        n = com._settle_skips(load(DEC)._G, skips, {}, lambda c: (asked.append(c.key), c.key[0] == "a")[1], lambda *_: False, {}, whole=whole)
        assert (len(asked), (n[ELSEWHERE], n[SAME], n[UNTOLD])) == (reads, want)
    assert "whole=False" in (SCRIPTS / f"{DEC}.py").read_text("utf-8")


def test_a_page_of_another_scan_refuses_the_tiff_once():
    skips = [com._Skip(com._OutputCase("t", "t.tif", f"o/t{p}.jxl", True, p), "elsewhere", False,
                       False) for p in range(3)]
    other = {}
    com._settle_skips(load(ENC)._G, skips, other, lambda c: c.data != 1, lambda *_: False, {})
    assert list(other) == ["t"] and other["t"].out == "o/t1.jxl" and not other["t"].undated


# ------------------------------------------------ the counts, in the wizard and the window

def test_the_counts_reach_the_window_and_history():
    """Each script's count, as the wizard prints it, read by the window; none is no line."""
    import jxl_photo as wizard
    from gui import memory
    from gui import summary as window
    assert com.SUMMARY_SKIPS == (*COUNTS, UNTOLD)
    w = wizard.InteractiveMenu.__new__(wizard.InteractiveMenu)
    total = {"ok": 0, "overwritten": 0, "skipped": 9, "unreadable": 0, "errors": 0}
    rep = {"index": 1, "mode": 8, "source": "E:\\Scans", "state": "ok", "summary": total}
    for ns in ((0, 0, 0, 0, 0), (8950, 12, 3, 1, 40), (0, 0, 2, 0, 0)):
        lines = w._build_manifest_summary_lines([rep], total, dict(zip(com.SUMMARY_SKIPS, ns)), [], [], [],
                                                1, 0, 0, False, False)
        text = "\n".join(x for x, _ in lines) + "\nENTRIES (full paths)\n  [1] mode 8 | ok | E:\\Scans\n"
        assert all(len(x) <= 80 for x, _ in lines) and ("menu 5" in text) == bool(ns[0]), text
        r = window.read_summary(text)
        want = {k: n for k, n in zip(
            ("skip_moved", "skip_same", "skip_name", "skip_unread", "skip_untold"), ns) if n}
        assert {k: r[k] for k in window.COUNTED if k in r} == want and r["total"]["same"] == 9
        r = {"at": 1.0, "spent": 1, "exit": 0, "state": "ok", "folders": 1, "log": "", "said": [], **r}
        assert window.say(r, 1) == "good"           # a renamed folder is no fault
        for ran in (True, False):
            step = memory.of_step("SCANS", dict(r, ran=ran, say="good"), "E:\\")
            assert {k: step[k] for k in window.COUNTED if k in step} == (want if ran else {})


@needs_tools
@pytest.mark.skipif(os.name != "nt", reason="drive letters")
def test_a_record_of_another_letter_is_no_doubt_and_is_not_written_over(tmp_path):
    """The window takes it for its own now, as the scripts do before they skip. The guard that
    decides about writing still wants the very path."""
    d = tmp_path / HOSTILE / "a"
    write_tiff(d / "x.tif", 1)
    go = (tmp_path, ENC, d, "--mode", "8", "--sync", *FAST)
    assert run(*go)[0] == 0
    b = (d / "x.jxl").read_bytes()
    at = b.index(b"jxlphoto-src:") + 13
    b = b[:at] + com._source_path_id("Q" + str(d / "x.tif")[1:]).encode() + b[at + 16:]
    (d / "x.jxl").write_bytes(b)
    rc, out = dry_then_real(*go)
    assert rc == 0 and counts(out) == [0, 0, 0, 0] and not said(out)
    write_tiff(d / "x.tif", scene(1) ** 1.2, date=60)
    rc, out = run(*go)
    assert rc == 1 and "REFUSING 1 file(s)" in out and (d / "x.jxl").read_bytes() == b


@needs_tools
@pytest.mark.parametrize("flags", [("--force-transcode",), ("--force-convert", "--distance", "1")],
                         ids=["packed", "converted"])
def test_a_photo_that_was_only_rated_is_no_other_photo(tmp_path, flags):
    """A skip loses nothing: what the proof for writing over cannot prove (small, soft or
    flat JPEGs without a time, as messengers send them) is no other photo for that. Another
    photo is still named."""
    from PIL import Image
    d, o = tmp_path / HOSTILE / "a", tmp_path / HOSTILE / "o"
    y, x = np.mgrid[0:360, 0:540] / 540
    page = np.full((360, 540, 3), 247, np.uint8)
    for row in range(30, 330, 14):
        for at in range(30, 500, 9):
            page[row:row + 7, at:at + 1 + (row * at) % 6] = 40
    sky = np.stack([120 + 60 * y, 160 + 50 * y, 225 + 20 * x], -1).round().astype(np.uint8)
    d.mkdir(parents=True)
    for name, a in (("page", page), ("sky", sky)):
        Image.fromarray(a).save(d / f"{name}.jpg", quality=75)
        set_date(d / f"{name}.jpg", OLD)
    write_jpeg(d / "scan.jpg", 1, quality=70)
    go = (TRA, d, o, "--mode", "2", *flags)
    assert run(tmp_path, *go)[0] == 0 and len(list(o.glob("*.jxl"))) == 3
    d = d.rename(d.with_name("renamed"))
    go = (TRA, d, *go[2:])
    for f in sorted(d.glob("*.jpg")):
        tag(f, "-XMP-xmp:Rating=3")
        set_date(f, OLD)
    before = look(o)
    for more in ((), ("--sync",)):
        rc, out = dry_then_real(tmp_path, *go, *more)
        assert rc == 0 and not refused_photos(out) and look(o) == before, out[-3000:]
    write_jpeg(d / "scan.jpg", 2, quality=70)
    rc, out = dry_then_real(tmp_path, *go)
    assert rc == 1 and refused_photos(out) == [str(d / "scan.jpg")] and look(o) == before, out[-3000:]

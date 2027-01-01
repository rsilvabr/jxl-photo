#!/usr/bin/env python3
"""Finished JXLs put in order for a program: --only LIST --answer OUT of the transcoder
(--repair-jbrd) and the recompressor (--refresh-explorer-thumbnails), and their looks,
--dry-run --answer OUT with and without --quick. The shapes and codes stand above
ORDER_LIST_KIND in jxl_photo_common.py.

What must hold: a file gets what the list allows and nothing else; what nobody could tell
is "unknown" and nothing is written; the picture never changes; at any cut the file is the
old one or the new one, whole.
"""
import ctypes
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")

import jxl_jpeg_transcoder as tr
import jxl_photo_common as com
import jxl_recompressor as rec

pytestmark = pytest.mark.skipif(not all(shutil.which(t) for t in ("cjxl", "djxl", "exiftool", "magick")), reason="needs the tools")
TR, REC = ROOT / "jxl_jpeg_transcoder.py", ROOT / "jxl_recompressor.py"
WORD = {TR: ["--repair-jbrd"], REC: ["--refresh-explorer-thumbnails", "--explorer-thumbnail", "on"]}
KEEP = ["--refresh-explorer-thumbnails", "--explorer-thumbnail", "keep"]
MARKS = ["-XMP-dc:Relation+=jxlphoto-src:0123456789abcdef", "-XMP-dc:Relation+=jxlphoto-srcsum:0123456789abcdef"]
NAME = "写真 [x] 100%"


def each(names, x):
    return {n: x for n in names}


def tool(*a, **k):
    subprocess.run([str(x) for x in a], check=True, capture_output=True, stdin=subprocess.DEVNULL, **k)


def run(script, *a, **k):
    return subprocess.run([sys.executable, str(script), *map(str, a)], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=300, check=False, **k)


def boxes(f):
    """[(type, a brob's inner type, header, payload)]"""
    b, out, i = Path(f).read_bytes(), [], 0
    if b[:2] == b"\xff\x0a":
        return [(b"bare", b"", b"", b)]
    while i < len(b):
        n, t = struct.unpack(">I4s", b[i:i + 8])
        n = n or len(b) - i
        out.append((t, b[i + 8:i + 12] if t == b"brob" else b"", b[i:i + 8], b[i + 8:i + n]))
        i += n
    return out


def picture(f):
    """What must never change: the image data, and the data that make the JPEG."""
    x = boxes(f)
    return hashlib.sha256(b"".join(p if t in (b"jxlc", b"bare") else p[4:] for t, _, _, p in x if t in (b"jxlc", b"jxlp", b"bare"))).hexdigest(), [p for t, _, _, p in x if t == b"jbrd"]


def jpeg_of(f):
    r = subprocess.run(["djxl", "--reconstruct_jpeg", str(f), "-", "--output_format=jpeg"], capture_output=True, check=False)
    return r.stdout if r.returncode == 0 else None


def exif(f):
    """(Through stdin: ExifTool takes no Japanese path on its command line.)"""
    r = subprocess.run(["exiftool", "-j", "-Make", "-Model", "-Artist", "-Title", "-ExposureTime", "-Relation", "-"], input=Path(f).read_bytes(), capture_output=True, check=False)
    return {k: v for k, v in json.loads(r.stdout or b"[{}]")[0].items() if k != "SourceFile"}


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    """One of each kind of file."""
    d = tmp_path_factory.mktemp("kinds")
    y, x = np.mgrid[0:240, 0:320]
    a = (np.stack([x * .7, y, (x + y) * .4], -1) + np.random.default_rng(1).integers(0, 40, (240, 320, 3))).clip(0, 255).astype(np.uint8)
    Image.fromarray(a).save(d / "plain.jpg", quality=92)
    Image.fromarray(a).save(d / "p.png")
    big = np.kron(a, np.ones((4, 4, 1), np.uint8))
    Image.fromarray(big ^ np.random.default_rng(2).integers(0, 32, big.shape, dtype=np.uint8)).save(d / "big.png")
    camera = ["-Make=Nikon", "-Model=Z 8", "-Artist=Pine", "-ExposureTime=1/250"]
    for f in ("plain.jpg", "p.png", "big.png"):
        tool("exiftool", "-q", "-overwrite_original", *camera, d / f)
    shutil.copy2(d / "plain.jpg", d / "xmp.jpg")
    tool("exiftool", "-q", "-overwrite_original", "-XMP-dc:Title=Alps", d / "xmp.jpg")

    def pack(src, name, *a):
        tool("cjxl", d / src, d / name, "--lossless_jpeg=1", "-e", "1", *a)
    pack("plain.jpg", "packed, hidden.jxl")
    pack("xmp.jpg", "packed with XMP, hidden.jxl")
    pack("plain.jpg", "packed, shown.jxl", "--compress_boxes=0")
    if com._exif_place(d / "packed, shown.jxl")[0] != "shown":
        com.reorder_jxl_boxes(d / "packed, shown.jxl")
    for was, name in (("packed with XMP, hidden.jxl", "marks, broken.jxl"), ("packed, hidden.jxl", "marks, comes back.jxl")):
        shutil.copy2(d / was, d / name)
        tool("exiftool", "-q", "-overwrite_original", *MARKS, d / name)
        com.reorder_jxl_boxes(d / name)
    b = bytearray((d / "marks, broken.jxl").read_bytes())
    at = b.index(b"jbrd") + 12
    b[at:at + 40] = bytes(40)
    (d / "marks, hopeless.jxl").write_bytes(b)
    b = bytearray((d / "packed, hidden.jxl").read_bytes())
    at = b.index(b"jbrd") + 12
    b[at:at + 40] = bytes(40)
    (d / "broken.jxl").write_bytes(b)
    tool("cjxl", d / "big.png", d / "master, hidden.jxl", "-d", "0", "-e", "1")
    tool("cjxl", d / "big.png", d / "lossy, hidden.jxl", "-d", "1", "-e", "1")
    tool("cjxl", d / "big.png", d / "master, shown.jxl", "-d", "0", "-e", "1")
    com._put_exif_first(d / "master, shown.jxl", com._exif_block_for_front(rec._G, d / "master, shown.jxl"))
    tool("cjxl", d / "big.png", d / "master, shown behind.jxl", "-d", "0", "-e", "1", "--compress_boxes=0")
    tool("cjxl", d / "p.png", d / "small, shown.jxl", "-d", "0", "-e", "1")
    com._put_exif_first(d / "small, shown.jxl", com._exif_block_for_front(rec._G, d / "small, shown.jxl"))
    Image.fromarray(a).save(d / "bare.png")
    tool("cjxl", d / "bare.png", d / "no EXIF.jxl", "-d", "0", "-e", "1")
    s = (d / "master, hidden.jxl").read_bytes()
    inner = bytes(16) + b"\3c2pa\0"
    jumd, text = struct.pack(">I4s", 8 + len(inner), b"jumd") + inner, struct.pack(">I4s", 10, b"json") + b"{}"
    (d / "signed.jxl").write_bytes(s + struct.pack(">I4s", 8 + len(jumd) + len(text), b"jumb") + jumd + text)
    return d


def look(script, folder, *more):
    """(first line, {name: its line}, last line, the run)"""
    out = Path(folder).parent / f"look-{script.stem}{'-quick' * ('--quick' in more)}.jsonl"
    r = run(script, folder, *WORD[script], "--dry-run", "--answer", out, *more)
    first, *lines, last = [json.loads(x) for x in out.read_text("utf-8").splitlines()]
    assert first["files"] == len(lines) and last == {"over": True, "exit": r.returncode}, r.stdout + r.stderr
    return first, {os.path.relpath(x["path"], folder): x for x in lines}, last, r


def write_list(folder, may, name="list.json"):
    """may: {name: (mends)}; size and date as they are now"""
    rows = []
    for n, m in may.items():
        st = os.stat(folder / n)
        rows.append({"path": str(folder / n), "size": st.st_size, "date": st.st_mtime_ns, "may": list(m)})
    f = folder.parent / name
    f.write_text(json.dumps({"kind": com.ORDER_LIST_KIND, "format": 1, "files": rows}), "utf-8")
    return f


def press(script, folder, may, *more, listed=None):
    """{name: (state, reason, [did])}, the run"""
    out = folder.parent / f"done-{script.stem}.jsonl"
    r = run(script, folder, *WORD[script], "--only", listed or write_list(folder, may), "--answer", out, *more)
    first, *lines, last = [json.loads(x) for x in out.read_text("utf-8").splitlines()]
    assert first["kind"] == com.ORDER_ANSWER_KIND and first["files"] == len(lines) and last == {"over": True, "exit": r.returncode}, r.stdout + r.stderr
    for x in lines:
        if os.path.exists(x["path"]):
            st = os.stat(x["path"])
            assert (x["size"], x["date"]) == (st.st_size, st.st_mtime_ns)
    return {os.path.relpath(x["path"], folder): (x["state"], x["reason"], x["did"]) for x in lines}, r


def folder_of(made, tmp_path, *names):
    d = tmp_path / NAME
    d.mkdir()
    for n in names:
        shutil.copy2(made / n, d / n)
    return d


def everything(d):
    return {str(f): (f.read_bytes(), f.stat().st_mtime_ns) for f in d.rglob("*") if f.is_file()}


PACKED = ["packed, hidden.jxl", "packed with XMP, hidden.jxl", "packed, shown.jxl", "marks, broken.jxl", "marks, comes back.jxl", "marks, hopeless.jxl", "broken.jxl"]
OTHERS = ["master, hidden.jxl", "lossy, hidden.jxl", "master, shown.jxl", "master, shown behind.jxl", "small, shown.jxl", "no EXIF.jxl", "signed.jxl"]
DONE = {
    # packed JPEGs: by the transcoder
    ("packed, hidden.jxl", "camera"): ("done", "", ["camera"]),
    ("packed, hidden.jxl", "jpeg"): ("right", "", []),
    ("packed, hidden.jxl", "jpeg camera"): ("done", "", ["camera"]),
    ("packed, hidden.jxl", "picture"): ("left", "packed", []),
    ("packed with XMP, hidden.jxl", "camera"): ("done", "", ["camera"]),
    ("packed, shown.jxl", "camera"): ("right", "", []),
    ("marks, broken.jxl", "camera"): ("left", "marks", []),
    ("marks, broken.jxl", "jpeg"): ("done", "", ["jpeg"]),
    ("marks, broken.jxl", "jpeg camera"): ("done", "", ["jpeg", "camera"]),
    ("marks, comes back.jxl", "camera"): ("done", "", ["camera"]),       # nothing is done to the marks
    ("marks, comes back.jxl", "jpeg"): ("right", "", []),
    ("marks, comes back.jxl", "jpeg camera"): ("done", "", ["camera"]),
    ("marks, hopeless.jxl", "camera"): ("left", "marks", []),
    ("marks, hopeless.jxl", "jpeg"): ("left", "broken", []),
    ("marks, hopeless.jxl", "jpeg camera"): ("left", "broken", []),
    ("broken.jxl", "camera"): ("left", "broken", []),
    ("broken.jxl", "jpeg camera"): ("left", "broken", []),
    # all others: by the recompressor
    ("master, hidden.jxl", "camera"): ("done", "", ["camera"]),
    ("master, hidden.jxl", "picture"): ("done", "", ["picture"]),
    ("master, hidden.jxl", "camera picture"): ("done", "", ["camera", "picture"]),
    ("master, hidden.jxl", "jpeg"): ("left", "not_packed", []),
    ("lossy, hidden.jxl", "camera"): ("done", "", ["camera"]),
    ("master, shown.jxl", "camera"): ("right", "", []),
    ("master, shown.jxl", "picture"): ("done", "", ["picture"]),
    ("master, shown behind.jxl", "camera"): ("right", "", []),
    ("master, shown behind.jxl", "picture"): ("left", "hides", []),
    ("master, shown behind.jxl", "camera picture"): ("done", "", ["camera", "picture"]),
    ("small, shown.jxl", "picture"): ("left", "small", []),
    ("no EXIF.jxl", "camera"): ("left", "no_exif", []),
    ("signed.jxl", "camera"): ("left", "signed", []),
    ("signed.jxl", "camera picture"): ("left", "signed", []),
}


@pytest.mark.parametrize("may", ["camera", "jpeg", "jpeg camera", "picture", "camera picture"])
def test_a_file_gets_what_the_list_allows_and_nothing_else(made, tmp_path, may):
    """Every row of the table: before, after, and what the other script says of it."""
    names = [n for n, m in DONE if m == may]
    d = folder_of(made, tmp_path, *names)
    before = everything(d)
    old = {n: (picture(d / n), jpeg_of(d / n), exif(d / n)) for n in names}
    tra, _ = press(TR, d, each(names, may.split()))
    listed = d.parent / "list.json"          # the very list, sizes of before: what the transcoder did does not disturb
    others, _ = press(REC, d, None, listed=listed)
    for n in names:
        mine, other = (tra, others) if n in PACKED else (others, tra)
        assert other[n][0] == "elsewhere", n
        assert mine[n] == DONE[n, may], n
        did = mine[n][2]
        assert set(did) <= set(may.split()), n
        now = d / n
        assert picture(now) == old[n][0], f"the picture of {n}"
        assert now.stat().st_mtime_ns == before[str(now)][1], n
        if not did:
            assert now.read_bytes() == before[str(now)][0], n
        tags = exif(now)
        assert {k: v for k, v in tags.items() if k != "Relation"} == {k: v for k, v in old[n][2].items() if k != "Relation"}, n
        assert ("jpeg" in did) == ("Relation" in old[n][2] and "Relation" not in tags), n
        if "camera" in did:
            assert com._exif_place(now)[0] == "shown", n
        elif "picture" in did:
            assert com._exif_place(now)[0] == com._exif_place(made / n)[0], n
        if "jpeg" in did:
            assert old[n][1] != jpeg_of(now) and jpeg_of(now), n
        elif n in PACKED:
            assert jpeg_of(now) == old[n][1], n
    assert sorted(f.name for f in d.iterdir()) == sorted(names)


# --- no answer is no no ------------------------------------------------------------------

@pytest.fixture
def main(monkeypatch, capsys):
    """main(module, words...) in this process: (exit code, what it said)"""
    monkeypatch.setattr(tr.time, "sleep", lambda s: None)

    def go(mod, *a):
        monkeypatch.setattr(sys, "argv", [mod.__name__ + ".py", *map(str, a)])
        with pytest.raises(SystemExit) as e:
            mod.main()
        got = capsys.readouterr()
        return e.value.code, got.out + got.err
    return go


def order(main, mod, folder, may, *more):
    """press(), in this process"""
    out = folder.parent / "done.jsonl"
    code, said = main(mod, folder, *WORD[TR if mod is tr else REC], "--only", write_list(folder, may), "--answer", out, *more)
    _, *lines, last = [json.loads(x) for x in out.read_text("utf-8").splitlines()]
    assert last == {"over": True, "exit": code}, said
    return {Path(x["path"]).name: (x["state"], x["reason"], x["did"]) for x in lines}, said


def djxl_says(monkeypatch, *answers):
    """What djxl says of a file (not of a copy of it), one after another; "real" asks it."""
    real, left = tr._ask_for_jpeg_itself, list(answers)

    def ask(path):
        if Path(path).suffix != ".jxl" or not left:
            return real(path)
        a = left.pop(0)
        return real(path) if a == "real" else a
    monkeypatch.setattr(tr, "_ask_for_jpeg_itself", ask)
    return left


NO, DEAD, BUSY, SHORT, OTHER = (None, "no"), (None, "tool"), (None, "open"), (None, "memory"), (b"\xff\xd8another", "")
SILENT = [((DEAD, DEAD), "tool"), ((BUSY, BUSY), "open"), ((SHORT,) * 4, "memory"), ((DEAD, NO, DEAD), "tool"), ((NO, DEAD), "tool"), ((NO, "real"), "differs"), ((NO, OTHER), "differs")]


@pytest.mark.parametrize("answers,reason", SILENT)
@pytest.mark.parametrize("name", ["packed, hidden.jxl", "marks, comes back.jxl"])
def test_no_answer_is_neither_repaired_nor_broken(made, tmp_path, monkeypatch, main, name, answers, reason):
    """The menu's real run and the list's: a good file, also one with the old marks, is left
    as it is when djxl gives no answer, or two."""
    d = folder_of(made, tmp_path, name)
    before = everything(d)
    left = djxl_says(monkeypatch, *answers)
    code, said = main(tr, d, "--repair-jbrd")
    assert not left and code == 1 and "NOT KNOWN" in said
    assert not any(w in said for w in ("REPAIRED (", "STILL BROKEN (", "EXIF MADE")) and "0 repaired, 0 still broken" in " ".join(said.split())
    assert everything(d) == before
    left = djxl_says(monkeypatch, *answers)
    got, _ = order(main, tr, d, {name: ["jpeg", "camera"]})
    assert not left and got == {name: ("unknown", reason, [])}
    assert everything(d) == before


@pytest.mark.parametrize("first", [DEAD, BUSY, SHORT])
def test_one_missing_answer_is_asked_again(made, tmp_path, monkeypatch, main, first):
    d = folder_of(made, tmp_path, "packed, hidden.jxl")
    djxl_says(monkeypatch, first)
    assert order(main, tr, d, {"packed, hidden.jxl": ["jpeg", "camera"]})[0] == {"packed, hidden.jxl": ("done", "", ["camera"])}


def test_the_mended_copy_that_gives_no_answer_mends_nothing(made, tmp_path, monkeypatch, main):
    names = ["marks, broken.jxl", "packed, hidden.jxl"]
    d = folder_of(made, tmp_path, *names)
    before, real = everything(d), tr._ask_for_jpeg_itself
    monkeypatch.setattr(tr, "_ask_for_jpeg_itself", lambda p: real(p) if Path(p).suffix == ".jxl" else SHORT)
    code, said = main(tr, d, "--repair-jbrd")
    assert code == 1 and "NOT KNOWN" in said and "STILL BROKEN (" not in said and "LEFT AS IS" in said.replace("\n", " ")
    assert everything(d) == before
    got, _ = order(main, tr, d, each(names, ["jpeg", "camera"]))
    assert got == each(names, ("unknown", "memory", []))
    assert everything(d) == before


def test_another_jpeg_in_between_the_look_and_the_mend(made, tmp_path, monkeypatch, main):
    """The JPEG of the question and the JPEG of the mend must be one."""
    d = folder_of(made, tmp_path, "packed, hidden.jxl")
    before = everything(d)
    djxl_says(monkeypatch, "real", OTHER)
    assert order(main, tr, d, {"packed, hidden.jxl": ["camera"]})[0] == {"packed, hidden.jxl": ("unknown", "differs", [])}
    assert everything(d) == before


def test_exiftool_that_says_nothing_is_not_no_marks(made, tmp_path, monkeypatch, main):
    d = folder_of(made, tmp_path, "marks, broken.jxl")
    before = everything(d)
    monkeypatch.setattr(tr, "_read_source_markers_batch", lambda paths: {})
    monkeypatch.setattr(tr, "_run_exiftool_argfile", lambda *a, **k: subprocess.CompletedProcess(a, 1, "", ""))
    code, said = main(tr, d, "--repair-jbrd")
    assert code == 1 and "NOT KNOWN" in said and "STILL BROKEN (" not in said
    monkeypatch.setattr(com, "_own_marks_in_boxes", lambda p: None)
    for may in (["jpeg"], ["camera"], ["jpeg", "camera"]):
        assert order(main, tr, d, {"marks, broken.jxl": may})[0] == {"marks, broken.jxl": ("unknown", "tool", [])}, may
    assert everything(d) == before


def test_an_old_djxl_never_says_broken(made, tmp_path, monkeypatch, main):
    names = ["broken.jxl", "marks, hopeless.jxl", "marks, broken.jxl"]
    d = folder_of(made, tmp_path, *names)
    monkeypatch.setattr(tr, "_tool_at_least", lambda t, *v: v < (0, 13))
    code, said = main(tr, d, "--repair-jbrd", "--dry-run")
    assert code == 1 and said.count("NOT KNOWN") == 2 and "STILL BROKEN (" not in said and "WOULD REPAIR" in said
    got, _ = order(main, tr, d, each(names, ["jpeg"]))
    assert got == {"broken.jxl": ("unknown", "old_djxl", []), "marks, hopeless.jxl": ("unknown", "old_djxl", []), "marks, broken.jxl": ("done", "", ["jpeg"])}


CAMERA = {"marks, comes back.jxl": ["camera"]}


@pytest.mark.parametrize("answers,reason", SILENT)
def test_marks_and_camera_alone_and_no_answer(made, tmp_path, monkeypatch, main, answers, reason):
    d = folder_of(made, tmp_path, *CAMERA)
    before, left = everything(d), djxl_says(monkeypatch, *answers)
    assert order(main, tr, d, CAMERA)[0] == {"marks, comes back.jxl": ("unknown", reason, [])}
    assert not left and everything(d) == before


@pytest.mark.parametrize("copy,want", [(None, None), (DEAD, ("unknown", "tool", [])), (SHORT, ("unknown", "memory", [])), (OTHER, ("left", "proof", [])), (NO, ("left", "proof", []))])
@pytest.mark.parametrize("second,first", [("real", ("done", "", ["camera"])), (DEAD, ("unknown", "tool", [])), (NO, ("unknown", "differs", [])), (OTHER, ("unknown", "differs", []))])
def test_marks_and_camera_alone_the_same_jpeg_before_the_swap(made, tmp_path, monkeypatch, main, second, first, copy, want):
    """It comes back once; then, where the EXIF is moved, the same JPEG must come out of the
    file again and out of its copy."""
    d = folder_of(made, tmp_path, *CAMERA)
    f = d / "marks, comes back.jxl"
    before, jpeg, relation = everything(d), jpeg_of(f), exif(f)["Relation"]
    djxl_says(monkeypatch, "real", second)
    ask = tr._ask_for_jpeg_itself
    monkeypatch.setattr(tr, "_ask_for_jpeg_itself", lambda p: ask(p) if Path(p).suffix == ".jxl" or copy is None else copy)
    want = first if first[0] != "done" or want is None else want
    assert order(main, tr, d, CAMERA)[0] == {f.name: want}
    if want[0] == "done":
        assert com._exif_place(f)[0] == "shown" and picture(f) == picture(made / f.name)
        assert jpeg_of(f) == jpeg and exif(f)["Relation"] == relation
    else:
        assert everything(d) == before


def test_marks_and_camera_alone_the_neighbours(made, tmp_path, main, writable):
    """EXIF shown already, damaged (plain and compressed), none; marks that are compressed; read-only."""
    d = tmp_path / NAME
    d.mkdir()
    writable(d)

    def put(name, jpg, plain):
        tool("cjxl", jpg, tmp_path / "a.jxl", "--lossless_jpeg=1", "-e", "1", *(["--compress_boxes=0"] if plain else []))
        tool("exiftool", "-q", "-m", "-overwrite_original", *MARKS, tmp_path / "a.jxl")
        com.reorder_jxl_boxes(tmp_path / "a.jxl")
        shutil.move(tmp_path / "a.jxl", d / name)
    b = bytearray((made / "plain.jpg").read_bytes())
    at = b.index(b"Exif\0\0") + 6
    b[at:at + 4] = b"XXXX"
    (tmp_path / "bad.jpg").write_bytes(b)
    put("shown.jxl", made / "plain.jpg", True)
    Image.open(made / "plain.jpg").save(tmp_path / "none.jpg", quality=90)
    put("none.jxl", tmp_path / "none.jpg", True)
    import imagecodecs
    out = []
    for t, _, h, p in boxes(made / "marks, comes back.jxl"):
        if t == b"xml ":
            p = b"xml " + imagecodecs.brotli_encode(p)
            h = struct.pack(">I4s", 8 + len(p), b"brob")
        out.append(h + p)
    (d / "marks compressed.jxl").write_bytes(b"".join(out))
    shutil.copy2(made / "marks, comes back.jxl", d / "read-only.jxl")
    os.chmod(d / "read-only.jxl", 0o400)
    for name, plain in (("bad.jxl", True), ("bad, compressed.jxl", False)):
        tool("cjxl", tmp_path / "bad.jpg", d / name, "--lossless_jpeg=1", "-e", "1", *(["--compress_boxes=0"] if plain else []))
        x = boxes(d / name)                                     # (ExifTool writes nothing into these: the marks as a box of their own)
        xmp = next(h + p for t, _, h, p in boxes(d / "shown.jxl") if t == b"xml ")
        (d / name).write_bytes(b"".join(h + p for _, _, h, p in x[:2]) + xmp + b"".join(h + p for _, _, h, p in x[2:]))
        assert com._own_marks_in_boxes(d / name)
    before = everything(d)
    names = sorted(f.name for f in d.iterdir())
    got, _ = order(main, tr, d, each(names, ["camera"]))
    assert got["shown.jxl"] == ("right", "", []) and got["none.jxl"] == ("left", "no_exif", []) and got["read-only.jxl"] == ("left", "read_only", [])
    assert got["bad.jxl"] == ("left", "exif", []) and got["bad, compressed.jxl"][0] == "left"
    assert "marks" not in {x[1] for x in got.values()}
    after = everything(d)
    assert {Path(k).name for k in before if before[k] != after[k]} <= {"marks compressed.jxl"} and com._own_marks_in_boxes(d / "marks compressed.jxl")
    assert ("camera" in got["marks compressed.jxl"][2]) == (before[str(d / "marks compressed.jxl")] != after[str(d / "marks compressed.jxl")])


def test_marks_and_camera_alone_and_another_jpeg(made, tmp_path, main):
    d = folder_of(made, tmp_path, *CAMERA)
    (d / "checksums.md5").write_text("0" * 32 + " *marks, comes back.jxl\n", "utf-8")
    before = everything(d)
    assert order(main, tr, d, CAMERA)[0] == {"marks, comes back.jxl": ("left", "another", [])}
    assert everything(d) == before


def test_another_jpeg_than_its_line_names(made, tmp_path, main):
    d = folder_of(made, tmp_path, "packed, hidden.jxl")
    (d / "checksums.md5").write_text("0" * 32 + " *packed, hidden.jxl\n", "utf-8")
    before = everything(d)
    assert order(main, tr, d, {"packed, hidden.jxl": ["jpeg", "camera"]})[0] == {"packed, hidden.jxl": ("left", "another", [])}
    code, said = main(tr, d, "--repair-jbrd")
    assert code == 1 and "REBUILDS ANOTHER JPEG" in said and everything(d) == before


# --- read-only, open, changed, no room -----------------------------------------------------

@pytest.fixture
def writable():
    """Read-only files get their flag back off, whatever the test did."""
    held = []
    yield held.append
    for d in held:
        for f in Path(d).rglob("*"):
            if f.is_file():
                os.chmod(f, 0o600)


def test_a_read_only_file_stays_and_nothing_beside_it(made, tmp_path, main, writable, monkeypatch):
    names = ["marks, broken.jxl", "packed, hidden.jxl", "master, hidden.jxl", "packed, shown.jxl"]
    d = folder_of(made, tmp_path, *names)
    temp = tmp_path / "temp"      # a temp folder of its own: what is made writable again afterwards is ours alone
    temp.mkdir(), monkeypatch.setattr(com.tempfile, "tempdir", str(temp))
    writable(d), writable(temp)
    for n in names:
        os.chmod(d / n, 0o400)
    before = everything(d)
    _, look_, _, _ = look(TR, d)
    assert (look_["marks, broken.jxl"]["state"], look_["marks, broken.jxl"]["read_only"]) == ("mendable", True)
    code, said = main(tr, d, "--repair-jbrd")
    said = " ".join(said.split())
    assert code == 1 and said.count("the file is read-only: left as it is") == 2 and "REPAIRED (" not in said and "PermissionError" not in said
    code, said = main(tr, d, "--repair-jbrd", "--dry-run")
    assert "WOULD REPAIR" in said and " ".join(said.split()).count("the file is read-only: left as it is") == 2
    got, _ = order(main, tr, d, each(names, ["jpeg", "camera"]))
    assert got == {"marks, broken.jxl": ("left", "read_only", []), "packed, hidden.jxl": ("left", "read_only", []), "master, hidden.jxl": ("elsewhere", "not_packed", []), "packed, shown.jxl": ("right", "", [])}
    got, _ = order(main, rec, d, each(names, ["camera", "picture"]), "--explorer-thumbnail", "on")
    assert got["master, hidden.jxl"] == ("left", "read_only", [])
    assert everything(d) == before


def held(f, share):
    k = ctypes.WinDLL("kernel32")
    k.CreateFileW.restype = ctypes.c_void_p
    h = k.CreateFileW(str(f), 0x80000000, share, None, 3, 0, None)
    assert h not in (None, ctypes.c_void_p(-1).value)
    return lambda: k.CloseHandle(ctypes.c_void_p(h))


@pytest.mark.skipif(os.name != "nt", reason="Windows")
@pytest.mark.parametrize("share", [0, 1, 3])                       # nobody may read; read; read and write, but not replace
def test_a_file_another_program_has(made, tmp_path, main, share):
    names = ["marks, broken.jxl", "packed, hidden.jxl", "master, hidden.jxl"]
    d = folder_of(made, tmp_path, *names)
    before, free = everything(d), [held(d / n, share) for n in names]
    try:
        a, _ = order(main, tr, d, each(names, ["jpeg", "camera"]))
        b, _ = order(main, rec, d, each(names, ["camera"]))
        if share:
            _, said = main(tr, d, "--repair-jbrd")
            assert " ".join(said.split()).count("open in another program, or no permission to write there") == 2 and "PermissionError" not in said
    finally:
        for f in free:
            f()
    for n in names:
        mine = b if n.startswith("master") else a
        assert mine[n] == ("left", "open", []), n
    assert everything(d) == before


def rewrite(f):
    """Another program saves the photo: other bytes, a new date."""
    f.write_bytes(f.read_bytes() + b"\0\0\0\x08free")
    os.utime(f, (1.7e9, 1.7e9))


def test_a_file_that_changed_since_the_look_is_passed_over(made, tmp_path, main):
    names = ["marks, broken.jxl", "packed, hidden.jxl", "master, hidden.jxl"]
    for only_date in (False, True):
        d = folder_of(made, tmp_path / str(only_date) if (tmp_path / str(only_date)).mkdir() is None else None, *names)
        listed = write_list(d, each(names, ["jpeg", "camera"]), "old.json")
        for n in names:
            os.utime(d / n, (1.7e9, 1.7e9)) if only_date else rewrite(d / n)
        before = everything(d)
        for script, mine in ((TR, names[:2]), (REC, names[2:])):
            got, _ = press(script, d, None, listed=listed)
            assert {n: got[n] for n in mine} == each(mine, ("left", "changed", []))
            assert all(got[n][0] == "elsewhere" for n in names if n not in mine)
        assert everything(d) == before


@pytest.mark.parametrize("name,mod,may", [("marks, broken.jxl", tr, ["jpeg"]), ("packed, hidden.jxl", tr, ["camera"]), ("master, hidden.jxl", rec, ["camera"])])
def test_a_file_saved_while_it_is_mended_is_never_put_back(made, tmp_path, monkeypatch, main, name, mod, may):
    d = folder_of(made, tmp_path, name)
    real = mod._flush_to_disk

    def flush(p):
        rewrite(d / name)
        return real(p)
    monkeypatch.setattr(mod, "_flush_to_disk", flush)
    got, _ = order(main, mod, d, {name: may})
    assert got == {name: ("left", "changed", [])}
    assert (d / name).read_bytes() == (made / name).read_bytes() + b"\0\0\0\x08free" and len(list(d.iterdir())) == 1


def test_a_file_saved_between_its_two_mends(made, tmp_path, monkeypatch, main):
    """The first is done and said, the second passes over what another program saved."""
    d = folder_of(made, tmp_path, "marks, broken.jxl")
    f, real = d / "marks, broken.jxl", tr._repair_one_jbrd

    def repair(*a, **k):
        r = real(*a, **k)
        rewrite(f)
        return r
    monkeypatch.setattr(tr, "_repair_one_jbrd", repair)
    got, _ = order(main, tr, d, {f.name: ["jpeg", "camera"]})
    assert got == {f.name: ("done", "changed", ["jpeg"])}
    assert f.read_bytes().endswith(b"free") and len(list(d.iterdir())) == 1


@pytest.mark.parametrize("name,mod,may", [("marks, broken.jxl", tr, ["jpeg"]), ("packed, hidden.jxl", tr, ["camera"]), ("master, hidden.jxl", rec, ["camera"])])
@pytest.mark.parametrize("fault,reason", [("copy", "full"), ("flush", "full"), ("swap", "open"), ("picture", "proof"), ("exif", "proof")])
def test_a_copy_that_fails_or_is_not_proven_changes_nothing(made, tmp_path, monkeypatch, main, name, mod, may, fault, reason):
    d = folder_of(made, tmp_path, name)
    before = everything(d)
    if name.startswith("packed") and fault in ("picture", "exif"):
        real = tr._common._ordered_box_parts                       # (its copy is put together in one place)

        def other(b):
            out = [list(x) for x in real(b)]
            for x in out:
                if x[0] == (b"Exif" if fault == "exif" else b"jxlc") or fault == "picture" and x[0] == b"jxlp":
                    x[2] = bytes(x[2])[:-1] + bytes([bytes(x[2])[-1] ^ 1])
            return [tuple(x) for x in out]
        monkeypatch.setattr(com, "_ordered_box_parts", other)
    elif fault == "exif" and mod is rec:
        put = com._put_exif_first
        monkeypatch.setattr(com, "_put_exif_first", lambda p, blob: put(p, blob[:-1] + bytes([blob[-1] ^ 1])))
    elif fault in ("picture", "exif"):
        real2 = shutil.copy2

        def copy2(a, b, **k):
            real2(a, b, **k)
            x = bytearray(Path(b).read_bytes())
            at = len(x) - 1 if fault == "picture" else x.index(b"Exif") + 30
            x[at] ^= 1
            Path(b).write_bytes(x)
        monkeypatch.setattr(mod.shutil, "copy2", copy2)
    elif fault == "copy":
        def no_room(*a, **k):
            raise OSError(28, "No space left on device")
        monkeypatch.setattr(mod.shutil, "copy2", no_room)
        monkeypatch.setattr(com, "_write_box_parts", no_room)
    elif fault == "flush":
        monkeypatch.setattr(mod, "_flush_to_disk", lambda p: False)
    else:
        def shut(a, b):
            if str(b).endswith(".jxl"):
                raise PermissionError(13, "Access is denied")
            return swap(a, b)
        swap = os.replace
        monkeypatch.setattr(mod.os, "replace", shut)
    got, said = order(main, mod, d, {name: may})
    assert everything(d) == before, said
    assert got[name][0] in ("left", "unknown") and got[name][2] == [], said
    if not (fault == "exif" or fault == "picture" and name.startswith("marks")):          # (another check may be the first to see it)
        assert got == {name: ("left", reason, [])}, said


def test_lines_that_cannot_be_read_or_written(made, tmp_path, monkeypatch, main):
    names = ["marks, broken.jxl", "packed, hidden.jxl"]
    d = folder_of(made, tmp_path, *names)
    for n in names:
        tr.store_jxl_self_hash_db(d / n, tr.md5_of_file(d / n))
    before = everything(d)
    monkeypatch.setattr(tr, "_append_checksum_line", lambda *a, **k: False)
    got, _ = order(main, tr, d, each(names, ["jpeg", "camera"]))
    assert got == each(names, ("left", "lines", []))
    if os.name == "nt":
        free = held(d / "checksums.md5", 0)
        try:
            got, _ = order(main, tr, d, each(names, ["jpeg", "camera"]))
            assert got == each(names, ("left", "lines", []))
            _, said = main(tr, d, "--repair-jbrd")
            assert " ".join(said.split()).count("its checksums.md5 cannot be read") == 2
        finally:
            free()
    assert everything(d) == before


def test_the_lines_follow_the_mend(made, tmp_path, main):
    names = ["marks, broken.jxl", "packed, hidden.jxl"]
    d = folder_of(made, tmp_path, *names)
    for n in names:
        tr.store_md5_db(d / n, hashlib.md5(jpeg_of(d / n) or b"x").hexdigest())
        tr.store_jxl_self_hash_db(d / n, tr.md5_of_file(d / n))
    got, _ = order(main, tr, d, each(names, ["jpeg", "camera"]))
    assert got == {names[0]: ("done", "", ["jpeg", "camera"]), names[1]: ("done", "", ["camera"])}
    for n in names:
        assert tr.read_md5_db(d / n) == hashlib.md5(jpeg_of(d / n)).hexdigest() and tr.read_jxl_self_hash_db(d / n) == tr.md5_of_file(d / n)
    _, a, _, _ = look(TR, d)
    assert {n: (x["state"], x["reason"]) for n, x in a.items()} == {names[0]: ("back", "mended"), names[1]: ("same", "")}


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_the_lines_of_a_file_that_could_not_be_replaced_stay_true(made, tmp_path, main):
    names = ["marks, broken.jxl", "packed, hidden.jxl"]
    d = folder_of(made, tmp_path, *names)
    for n in names:
        tr.store_md5_db(d / n, hashlib.md5(jpeg_of(d / n) or b"x").hexdigest())
        tr.store_jxl_self_hash_db(d / n, tr.md5_of_file(d / n))
    was = [(tr.read_md5_db(d / n), tr.read_jxl_self_hash_db(d / n)) for n in names]
    free = [held(d / n, 3) for n in names]
    try:
        assert order(main, tr, d, each(names, ["jpeg", "camera"]))[0] == each(names, ("left", "open", []))
    finally:
        for f in free:
            f()
    assert [(tr.read_md5_db(d / n), tr.read_jxl_self_hash_db(d / n)) for n in names] == was


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_the_day_it_was_made_and_hidden_stay(made, tmp_path, main):
    names = ["marks, broken.jxl", "packed, hidden.jxl"]
    d = folder_of(made, tmp_path, *names)
    for n in names:
        com._set_windows_facts(d / n, ((0, 0x1C00000), 0x2))
    was = [com._windows_facts(d / n) for n in names]
    got, _ = order(main, tr, d, each(names, ["jpeg", "camera"]))
    assert all(x[0] == "done" for x in got.values()) and [com._windows_facts(d / n) for n in names] == was and was[0][1] == 0x2


def test_cloud_gone_and_set_aside(made, tmp_path, monkeypatch, main):
    names = ["packed, hidden.jxl", "master, hidden.jxl"]
    d = folder_of(made, tmp_path, *names)
    aside = d / com.ASIDE_FOLDER / "2026-12-29"
    aside.mkdir(parents=True)
    (aside / com.ASIDE_JOURNAL).write_text("{}", "utf-8")
    for n in names:
        shutil.copy2(d / n, aside / n)
    aside_names = [str((aside / n).relative_to(d)) for n in names]
    listed = write_list(d, each(names + aside_names, ["camera"]))
    before = everything(d)
    for script in (TR, REC):
        got, _ = press(script, d, None, listed=listed)
        assert all(got[n] == ("left", "aside", []) for n in aside_names)
    _, seen, _, _ = look(TR, d)
    assert set(seen) == set(names)
    shutil.copy2(made / names[0], d / names[0]), shutil.copy2(made / names[1], d / names[1])
    os.unlink(d / names[0])
    assert press(TR, d, None, listed=listed)[0][names[0]] == ("left", "gone", []) == press(REC, d, None, listed=listed)[0][names[0]]
    d2 = folder_of(made, tmp_path / "2" if (tmp_path / "2").mkdir() is None else None, *names)
    if os.name == "nt":
        k = ctypes.WinDLL("kernel32")
        for n in names:
            assert k.SetFileAttributesW(str(d2 / n), 0x1000)       # OFFLINE: only its name is here
        before = everything(d2)
        for mod in (tr, rec):
            assert order(main, mod, d2, each(names, ["camera"]))[0] == each(names, ("left", "cloud", []))
        assert everything(d2) == before


# --- leftovers -----------------------------------------------------------------------------

HEX = "0123456789abcdef" * 2


def old(p, data):
    from test_orphan_temps import _age_every_date
    p.write_bytes(data)
    _age_every_date(p, time.time() - 7200)
    return p


def sentences(said):
    """(how often a leftover may be the photo, how often it is only unfinished)"""
    said = " ".join(said.split())
    return said.count("may be the photo itself"), said.count("unfinished file of a run that was ended")


def test_a_leftover_whose_jxl_is_gone_is_named_and_never_removed(made, tmp_path, main):
    d = folder_of(made, tmp_path, "packed, hidden.jxl", "master, hidden.jxl")
    photo, packed = (made / "master, shown.jxl").read_bytes(), (made / "packed, shown.jxl").read_bytes()
    shutil.copy2(made / "master, shown.jxl", d / "photo.jxl")
    (d / "sub").mkdir()
    alone = [old(d / f"{HEX}_gone.jxl.tmp", photo), old(d / "sub" / f"{HEX}_repair_gone.tmp", packed), old(d / f"{HEX}_repair_photo.jxl.tmp", photo), old(d / f"{HEX}_cut.jxl.tmp", photo[:5000])]
    swept = [old(d / f"{HEX}_photo.jxl.tmp", photo), old(d / f"{HEX}_repair_packed, hidden.tmp", packed), old(d / f"{HEX}_master, hidden.jxl.tmp", photo)]
    not_ours = [old(d / f"{HEX}_gone.tif.tmp", b"II*\0" + bytes(50)), old(d / f"{HEX[1:]}_gone.jxl.tmp", photo)]
    os.chmod(swept[0], 0o400), os.chmod(swept[1], 0o400)
    before = everything(d)
    want = {str(p): (p.name != alone[3].name) for p in alone}
    for script, more in ((TR, []), (REC, []), (TR, ["--quick"]), (REC, ["--quick"])):
        first, _, _, r = look(script, d, *more)
        assert {x["path"]: x["whole"] for x in first["leftovers"]} == want, (script, more)
        assert not any(x["young"] for x in first["leftovers"]) and sentences(r.stdout) == (3, 1)
    for args in ([TR, d, "--repair-jbrd", "--dry-run"], [REC, d, "--mode", "8", *KEEP, "--dry-run"]):
        assert sentences(run(*args).stdout) == (3, 1)
    assert everything(d) == before
    press(TR, d, {"packed, hidden.jxl": ["camera"]})
    press(REC, d, {"master, hidden.jxl": ["camera"], "photo.jxl": ["camera"]})
    assert not any(p.exists() for p in swept)
    run(TR, d, "--repair-jbrd"), run(REC, d, "--mode", "8", *KEEP)
    # A name whose stem is another photo's whole name.
    shutil.copy2(made / "master, shown.jxl", d / "gone.jxl.jxl")
    run(REC, d, "--mode", "8", *KEEP)
    assert all(p.exists() for p in alone[1:] + not_ours) and (d / f"{HEX}_gone.jxl.tmp").exists()


@pytest.mark.parametrize("mod", [tr, rec])
def test_the_sweep_of_every_run_leaves_the_photo(made, tmp_path, mod):
    d = folder_of(made, tmp_path)
    p = old(d / f"{HEX}_photo.jxl.tmp", (made / "master, shown.jxl").read_bytes())
    assert mod._sweep_orphan_temps([d / "photo.jxl"]) == 0 and p.exists()
    shutil.copy2(made / "master, shown.jxl", d / "photo.jxl")
    assert mod._sweep_orphan_temps([d / "photo.jxl"]) == 1 and not p.exists()


@pytest.mark.parametrize("mod", [tr, rec])
@pytest.mark.parametrize("kind,words", [("whole", (1, 0)), ("bare", (1, 0)), ("held", (1, 0)), ("cut", (0, 1))])
def test_the_sweep_frightens_only_where_it_may_be_the_photo(made, tmp_path, caplog, mod, kind, words):
    d = folder_of(made, tmp_path)
    data = (made / "master, shown.jxl").read_bytes()
    p = old(d / f"{HEX}_photo.jxl.tmp", {"cut": data[:9000], "bare": b"".join(p if t == b"jxlc" else p[4:] for t, _, _, p in boxes(made / "master, shown.jxl") if t in (b"jxlc", b"jxlp"))}.get(kind, data))
    assert kind != "bare" or p.read_bytes()[:2] == b"\xff\x0a"
    free = held(p, 0) if kind == "held" and os.name == "nt" else lambda: None
    caplog.set_level("INFO")
    try:
        assert mod._sweep_orphan_temps([d / "photo.jxl"]) == 0 and sentences(caplog.text) == (0, 0)
        com._sweep_leftovers_again(mod._G)
    finally:
        free()
    assert p.exists() and sentences(caplog.text) == words
    caplog.clear()
    com._sweep_leftovers_again(mod._G)                      # once a run
    assert sentences(caplog.text) == (0, 0)
    mod._sweep_orphan_temps([d / "photo.jxl"])
    (d / "photo.jxl").write_bytes(data)
    com._sweep_leftovers_again(mod._G)
    assert not p.exists() and sentences(caplog.text) == (0, 0)


# --- the list, and the words -----------------------------------------------------------------

def test_a_list_with_anything_odd_does_nothing(made, tmp_path):
    names = ["packed, hidden.jxl", "marks, broken.jxl"]
    d = folder_of(made, tmp_path, *names)
    (tmp_path / "elsewhere.jxl").write_bytes((made / names[0]).read_bytes())
    good = write_list(d, each(names, ["jpeg", "camera"])).read_text("utf-8")
    j = json.loads(good)

    def but(**k):
        x = json.loads(good)
        x["files"][1].update(k)
        return json.dumps(x)
    a, out = j["files"], tmp_path / "o.jsonl"
    bad = [good[:-2], good[:len(good) // 2], "", "[]", "null", good + "x", json.dumps(a), json.dumps({**j, "kind": "x"}), json.dumps({**j, "format": 2}), json.dumps({**j, "format": True}),
           *(but(path=str(d / n)) for n in ("*.jxl", "packed, hidde?.jxl", "packed<.jxl", "a>.jxl", 'a"b.jxl', "a|b.jxl", "packed, hidden.jxl:x.jxl")), but(path=str(d / "*" / names[1])),
           json.dumps({**j, "files": []}), json.dumps({**j, "more": 1}), json.dumps({"kind": j["kind"], "files": a}), json.dumps({**j, "files": [a[0], a[0]]}),
           json.dumps({**j, "files": [a[0], {**a[0], "path": a[0]["path"].upper().replace(".JXL", ".jxl")}]}), json.dumps({**j, "files": [a[0], a[1]["path"]]}),
           but(may=[]), but(may="camera"), but(may=["camera", "all"]), but(may=["camera", "camera"]), but(may=[["camera"]]), but(size=1.5), but(size=str(a[1]["size"])), but(size=True), but(date=None), but(date=float(a[1]["date"])), but(more=1),
           but(path=names[1]), but(path=str(tmp_path / "elsewhere.jxl")), but(path=str(d / "x" / ".." / names[1])), but(path=str(d) + "/" + names[1]), but(path=str(d / "photo.tif")), but(path=str(d)), but(path=5), but(path=a[1]["path"] + " "),
           good.replace('"may": ["jpeg", "camera"]}]', '"may": ["jpeg"], "may": ["jpeg", "camera"]}]')]
    before = everything(d)
    for n, text in enumerate(bad):
        f = tmp_path / "bad.json"
        f.write_text(text, "utf-8")
        with pytest.raises(ValueError):
            com._order_list(f, d)
        if n in (0, 3, 10, 21, 26, 36):
            for script in (TR, REC):
                r = run(script, d, *WORD[script], "--only", f, "--answer", out)
                assert r.returncode == 2 and "nothing was done" in " ".join(r.stderr.split()) and not out.exists(), r.stderr
    f.write_bytes(good.encode("utf-16"))
    with pytest.raises(ValueError):
        com._order_list(f, d)
    with pytest.raises(OSError):
        com._order_list(tmp_path / "none.json", d)
    assert everything(d) == before and len(com._order_list(write_list(d, each(names, ["jpeg"])), d)) == 2


def test_which_words_go_together(made, tmp_path):
    d = folder_of(made, tmp_path, "packed, hidden.jxl", "master, hidden.jxl")
    listed, out = write_list(d, {"packed, hidden.jxl": ["camera"]}), tmp_path / "o.jsonl"
    before = everything(d)
    for script in (TR, REC):
        w = WORD[script]
        for a in ([*w, "--only", listed], [*w, "--answer", out], [*w, "--only", listed, "--answer", out, "--dry-run"], [*w, "--quick", "--answer", out], [*w, "--quick", "--dry-run"], ["--only", listed, "--answer", out], ["--dry-run", "--answer", out],
                  [*w, "--only", listed, "--answer", tmp_path / "o.txt"], [*w, "--only", listed, "--answer", tmp_path / "no" / "o.jsonl"]):
            r = run(script, d, *a)
            assert r.returncode == 2 and "error" in r.stderr, (a, r.stderr)
        r = run(script, d / "packed, hidden.jxl", *w, "--only", listed, "--answer", out)
        assert r.returncode == 2
        out.write_text("my notes", "utf-8")
        assert run(script, d, *w, "--only", listed, "--answer", out).returncode == 2 and out.read_text("utf-8") == "my notes"
        out.unlink()
    pictures = write_list(d, {"master, hidden.jxl": ["picture"]}, "p.json")
    for policy in ("keep", "off"):
        assert run(REC, d, "--refresh-explorer-thumbnails", "--explorer-thumbnail", policy, "--only", pictures, "--answer", out).returncode == 2
    assert run(REC, d, "--refresh-explorer-thumbnails", "--explorer-thumbnail", "off", "--dry-run", "--answer", out).returncode == 2
    assert everything(d) == before and not out.exists()


def test_camera_data_alone_where_small_pictures_are_off(made, tmp_path):
    """"off" would take small pictures out: a list that allows none is done all the same, and leaves them."""
    d = folder_of(made, tmp_path, "master, hidden.jxl", "lossy, hidden.jxl")
    may = dict.fromkeys(os.listdir(d), ["camera"])
    off, _ = press(REC, d, may, "--explorer-thumbnail", "off")
    was = {f.name: f.read_bytes() for f in d.iterdir()}
    for n in may:
        shutil.copy2(made / n, d / n)
    (tmp_path / f"done-{REC.stem}.jsonl").unlink()
    keep, _ = press(REC, d, may, "--explorer-thumbnail", "keep")
    assert off == keep == dict.fromkeys(may, ("done", "", ["camera"])) and was == {f.name: f.read_bytes() for f in d.iterdir()}


def test_only_the_files_of_the_list(made, tmp_path):
    names = ["packed, hidden.jxl", "marks, broken.jxl", "master, hidden.jxl", "lossy, hidden.jxl"]
    d = folder_of(made, tmp_path, *names)
    before = everything(d)
    press(TR, d, {names[0]: ["camera"]}), press(REC, d, {names[2]: ["camera"]})
    after = everything(d)
    assert {k for k in before if before[k] != after[k]} == {str(d / names[0]), str(d / names[2])} and set(after) == set(before)
    got, _ = press(TR, d, {names[0]: ["camera"]})                  # a second time: nothing to do
    assert got == {names[0]: ("right", "", [])} and everything(d) == after


def test_the_answer_that_cannot_be_written_stops_the_run(made, tmp_path, monkeypatch, main):
    d = folder_of(made, tmp_path, "packed, hidden.jxl")
    real = com._AnswerFile.line

    def line(self, **k):
        if "path" in k:
            raise com._AnswerLost("no room")
        real(self, **k)
    monkeypatch.setattr(com._AnswerFile, "line", line)
    code, said = main(tr, d, *WORD[TR], "--only", write_list(d, {"packed, hidden.jxl": ["camera"]}), "--answer", tmp_path / "o.jsonl")
    assert code == 2 and "stopped" in said


# --- the looks -------------------------------------------------------------------------------

def test_both_scripts_name_the_same_files(made, tmp_path):
    d = folder_of(made, tmp_path, "packed, hidden.jxl", "master, hidden.jxl")
    for sub in ("recompressed_jxl", "16B_JXL_small", "x_small", "converted_jxl", "_EXPORT/16B_JXL", "deep/er"):
        (d / sub).mkdir(parents=True)
        shutil.copy2(made / "small, shown.jxl", d / sub / "a copy.JXL")
    shutil.copy2(made / "small, shown.jxl", d / "x_jxlphoto-error.jxl")
    (d / "folder.jxl").mkdir()
    (d / com.ASIDE_FOLDER).mkdir()
    (d / com.ASIDE_FOLDER / com.ASIDE_JOURNAL).write_text("{}", "utf-8")
    shutil.copy2(made / "small, shown.jxl", d / com.ASIDE_FOLDER / "aside.jxl")
    if os.name == "nt":
        for link, to in (("again", d / "deep"), ("deep/loop", d)):
            subprocess.run(["cmd", "/c", "mklink", "/J", str(d / link), str(to)], check=True, capture_output=True)
    names = {"packed, hidden.jxl", "master, hidden.jxl", "x_jxlphoto-error.jxl"} | {os.path.join(*s.split("/"), "a copy.JXL") for s in ("recompressed_jxl", "16B_JXL_small", "x_small", "converted_jxl", "_EXPORT/16B_JXL", "deep/er")}
    for script, more in ((TR, []), (REC, []), (TR, ["--quick"]), (REC, ["--quick"])):
        _, a, _, _ = look(script, d, *more)
        assert set(a) == names, (script.name, more)


def test_the_look_says_what_the_run_does(made, tmp_path):
    """The recompressor's dry run with --answer, and then the list made of it."""
    d = folder_of(made, tmp_path, *OTHERS, "packed, hidden.jxl")
    before = everything(d)
    first, a, _, _ = look(REC, d)
    assert first["dry"] is True and first["script"] == "jxl_recompressor" and everything(d) == before
    assert {k for k, x in a.items() if x["state"] == "elsewhere"} == {"packed, hidden.jxl"}
    will = {k: x["did"] for k, x in a.items() if x["state"] == "would"}
    got, _ = press(REC, d, will)
    for k, did in will.items():                 # (a small picture is only tried: a file may be too small for one)
        assert got[k][2] == did or got[k][1] == "small" and got[k][2] == [x for x in did if x == "camera"], k
    assert {k for k, x in will.items() if "camera" in x} == {"master, hidden.jxl", "lossy, hidden.jxl", "master, shown behind.jxl"}


def test_the_quick_look(made, tmp_path):
    d = folder_of(made, tmp_path, *PACKED, *OTHERS)
    (d / "cut.jxl").write_bytes((made / "master, hidden.jxl").read_bytes()[:9000])
    (d / "empty.jxl").write_bytes(b"")
    before, t = everything(d), time.time()
    first, a, last, _ = look(REC, d, "--quick")
    assert first["kind"] == com.ORDER_QUICK_KIND and everything(d) == before and time.time() - t < 30
    assert look(TR, d, "--quick")[1] == a
    assert {k for k, x in a.items() if x["packed"]} == set(PACKED)
    assert {k for k, x in a.items() if x["marks"]} == {k for k in PACKED if k.startswith("marks")}
    assert all(x["jpeg"] == ("not asked" if x["packed"] else None) for x in a.values())          # it never says that a JPEG comes back
    assert {k: x["camera"] for k, x in a.items() if x["state"] == "known"} == {k: com._exif_place(d / k)[0] for k in PACKED + OTHERS}
    assert {k for k, x in a.items() if x["lossless"] is False} == {"lossy, hidden.jxl"} | set(PACKED) or all(a[k]["lossless"] for k in ("master, hidden.jxl", "small, shown.jxl"))
    assert [k for k, x in a.items() if x["signed"]] == ["signed.jxl"]
    assert (a["cut.jxl"]["state"], a["cut.jxl"]["reason"], a["empty.jxl"]["state"]) == ("unknown", "damaged", "unknown") and last["exit"] == 1
    assert {k for k, x in a.items() if x["picture"] == "there"} == set()
    press(REC, d, {"master, shown.jxl": ["picture"]})
    assert look(REC, d, "--quick")[1]["master, shown.jxl"]["picture"] == "there"


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_the_quick_look_says_when_it_cannot_tell(made, tmp_path, monkeypatch, main):
    names = ["packed, hidden.jxl", "marks, broken.jxl", "master, hidden.jxl"]
    d = folder_of(made, tmp_path, *names)
    b = boxes(d / "packed, hidden.jxl")
    broken = b"".join(h + (p[:4] + b"\xff" * (len(p) - 4) if i == b"xml " else p) for t, i, h, p in boxes(d / "marks, broken.jxl"))
    assert b
    free = held(d / names[2], 0)
    (d / names[1]).write_bytes(broken) if any(i == b"xml " for _, i, _, _ in boxes(made / names[1])) else monkeypatch.setattr(com, "_own_marks_in_boxes", lambda p: None if "marks" in str(p) else False)
    try:
        code, said = main(tr, d, "--repair-jbrd", "--dry-run", "--quick", "--answer", tmp_path / "q.jsonl")
    finally:
        free()
    a = {Path(x["path"]).name: x for x in map(json.loads, (tmp_path / "q.jsonl").read_text("utf-8").splitlines()) if "path" in x}
    assert code == 1 and (a[names[2]]["state"], a[names[2]]["reason"]) == ("unknown", "open")
    assert a[names[1]]["untold"] == ["marks"] and a[names[1]]["marks"] is None and a[names[0]]["untold"] == [] and a[names[0]]["marks"] is False
    assert "2 of them could not be told" in " ".join(said.split())


# --- after the check of 29 December -------------------------------------------------------------

BROKEN = "marks, broken.jxl"


def lines_of(d):
    f = d / "checksums.md5"
    return [x.split() for x in f.read_text("utf-8").splitlines()] if f.exists() else []


def answers_of(out):
    return {Path(x["path"]).name: x for x in map(json.loads, Path(out).read_text("utf-8").splitlines()) if "path" in x}


def exiftool_edits(monkeypatch, result):
    """What ExifTool does when it is to write; its reading goes on."""
    real = tr._run_exiftool_argfile

    def et(lines, *a, **k):
        if "-overwrite_original" not in lines:
            return real(lines, *a, **k)
        if isinstance(result, Exception):
            raise result
        return subprocess.CompletedProcess(lines, *result)
    monkeypatch.setattr(tr, "_run_exiftool_argfile", et)


@pytest.mark.parametrize("fault,state,reason", [
    (subprocess.TimeoutExpired("exiftool", 60), "unknown", "tool"),
    ((1, "", "Error: Error writing x.tmp - No space left on device"), "left", "full"),
    ((1, "", "Error: Error renaming x.tmp_exiftool_tmp to x.tmp"), "unknown", "tool"),
    ((0, "    1 image files updated", ""), "unknown", "tool")])        # it says that it did, and the marks are there
def test_a_copy_nobody_could_write_is_no_no(made, tmp_path, monkeypatch, main, fault, state, reason):
    d = folder_of(made, tmp_path, BROKEN)
    before = everything(d)
    exiftool_edits(monkeypatch, fault)
    assert order(main, tr, d, {BROKEN: ["jpeg", "camera"]})[0] == {BROKEN: (state, reason, [])}
    a = tr._answer_of(d / BROKEN, "broken", {"stat": tr._stat_identity(d / BROKEN), "why": "no"})
    assert (a["state"], a["reason"]) == ("unread", "tool")
    code, said = main(tr, d, "--repair-jbrd")
    assert code == 1 and everything(d) == before and ("NOT KNOWN" in said) == (state == "unknown")
    code, said = main(tr, d, "--repair-jbrd", "--dry-run")
    assert code == 1 and "WOULD REPAIR" not in said and everything(d) == before


def test_a_copy_that_was_damaged_on_the_way_is_no_no(made, tmp_path, monkeypatch, main):
    """The copy says no because it is no copy: that is no word about the file."""
    d = folder_of(made, tmp_path, BROKEN)
    before, real = everything(d), shutil.copy2

    def copy2(a, b, **k):
        real(a, b, **k)
        x = bytearray(Path(b).read_bytes())
        at = x.index(b"jbrd") + 12
        x[at:at + 40] = bytes(40)
        Path(b).write_bytes(x)
    monkeypatch.setattr(tr.shutil, "copy2", copy2)
    assert order(main, tr, d, {BROKEN: ["jpeg"]})[0] == {BROKEN: ("left", "proof", [])}
    a = tr._answer_of(d / BROKEN, "broken", {"stat": tr._stat_identity(d / BROKEN), "why": "no"})
    assert (a["state"], a["reason"]) == ("unread", "tool") and everything(d) == before


def test_lines_made_by_md5sum(made, tmp_path, main):
    """Its line is the JXL's own sum. The file that comes back does so after the mend too, for the
    look and for a second press, and nobody claims to know that it is the original."""
    names = ["packed, hidden.jxl", BROKEN]
    for only in (["camera"], ["jpeg", "camera"], None):
        top = tmp_path / str(only)
        top.mkdir()
        d = folder_of(made, top, *names)
        (d / "checksums.md5").write_text("".join(f"{tr.md5_of_file(d / n)} *{n}\n" for n in names), "utf-8")
        if only is None:
            code, _ = main(tr, d, "--repair-jbrd")
            assert code == 0
        else:
            order(main, tr, d, each(names, only))
        mended = names if only != ["camera"] else names[:1]             # (the other keeps its marks: not allowed)
        after, a = everything(d), look(TR, d)[1]
        for n in mended:
            assert (a[n]["state"], a[n]["reason"]) == ("back", "no_line"), (only, n)
        assert order(main, tr, d, each(mended, ["jpeg", "camera"]))[0] == each(mended, ("right", "", []))
        assert everything(d) == after
        assert main(tr, d, "--repair-jbrd")[0] == 0
        assert tr.read_md5_db(d / names[0]) == hashlib.md5(jpeg_of(d / names[0])).hexdigest()


def copy_says(monkeypatch, *answers):
    """What djxl says of the copy, one after another; "real" and then all others: what it does say."""
    real, left = tr._ask_for_jpeg_itself, list(answers)

    def ask(path):
        a = left.pop(0) if left and Path(path).suffix == ".tmp" else "real"
        r = real(path)
        if a == "half":
            return r[0][:len(r[0]) // 2], ""
        if a == "flip":
            return bytes([*r[0][:-9], r[0][-9] ^ 4, *r[0][-8:]]), ""
        return r if a == "real" else a
    monkeypatch.setattr(tr, "_ask_for_jpeg_itself", ask)


@pytest.mark.parametrize("answers,want", [(("half",), "done"), (("flip",), "done"), (("real", "half"), "done"), (("real", "half", "flip"), "differs"), ((NO,), "done"), (("real", NO, NO), "differs"), ((NO, NO), "broken"), ((DEAD, "half"), "done"), (("half", DEAD, DEAD), "tool")])
def test_the_mended_copy_is_believed_when_two_answers_agree(made, tmp_path, monkeypatch, main, answers, want):
    d = folder_of(made, tmp_path, BROKEN)
    jpeg = hashlib.md5((made / "xmp.jpg").read_bytes()).hexdigest()
    (d / "checksums.md5").write_text(f"{jpeg}  {BROKEN}\n", "utf-8")
    before = everything(d)
    copy_says(monkeypatch, *answers)
    got = order(main, tr, d, {BROKEN: ["jpeg"]})[0][BROKEN]
    if want == "done":
        assert got == ("done", "", ["jpeg"]) and tr.read_md5_db(d / BROKEN) == hashlib.md5(jpeg_of(d / BROKEN)).hexdigest()
    else:
        assert got == ("left" if want == "broken" else "unknown", want, []) and everything(d) == before


@pytest.mark.parametrize("line,original,state", [("its own", True, ("same", "")), ("another", False, ("back", "mended")), ("none", None, ("back", "no_line")), ("own only", None, ("back", "no_line"))])
def test_whether_the_original_came_back_is_said(made, tmp_path, main, line, original, state):
    """`original` of the press, and the next look; the sum of before is kept, by a second press too."""
    d = folder_of(made, tmp_path, BROKEN)
    f = d / BROKEN
    first = jpeg_of(made / "packed with XMP, hidden.jxl")
    # What comes back once the marks are out, asked of a copy.
    probe = folder_of(made, tmp_path / "p" if (tmp_path / "p").mkdir() is None else None, BROKEN)
    order(main, tr, probe, {BROKEN: ["jpeg"]})
    comes = hashlib.md5(jpeg_of(probe / BROKEN)).hexdigest()
    assert first
    was = {"its own": comes, "another": "ab" * 16}.get(line)
    if was:
        (d / "checksums.md5").write_text(f"{was}  {BROKEN}\n", "utf-8")
    if line == "own only":
        (d / "checksums.md5").write_text(f"{tr.md5_of_file(f)}  {BROKEN}{tr.JXL_SELF_HASH_SUFFIX}\n", "utf-8")
    assert order(main, tr, d, {BROKEN: ["jpeg", "camera"]})[0][BROKEN] == ("done", "", ["jpeg", "camera"])
    x = answers_of(d.parent / "done.jsonl")[BROKEN]
    assert x["original"] is original and x["jpeg"] == comes
    for _ in range(2):
        a = look(TR, d)[1][BROKEN]
        assert (a["state"], a["reason"], a["jpeg"]) == (*state, comes)
        main(tr, d, "--repair-jbrd")                        # (nothing to do, and nothing forgotten)
    if line == "another":
        assert any(was in x[0] for x in lines_of(d)) and tr._jpeg_named(f) == was
    if line == "none":
        assert not (d / "checksums.md5").exists()
    # A line that a new encode files under this name ends it.
    if was:
        tr.store_md5_db(f, comes)
        assert look(TR, d)[1][BROKEN]["state"] == "same"


def test_a_run_ended_between_the_lines_and_the_swap_forgets_no_sum(made, tmp_path, monkeypatch, main):
    d = folder_of(made, tmp_path, BROKEN)
    (d / "checksums.md5").write_text(f"{'ab' * 16}  {BROKEN}\n", "utf-8")

    class Cut(BaseException):
        pass

    def cut(a, b):
        if str(b).endswith(".jxl"):
            raise Cut
        return swap(a, b)
    swap = os.replace
    with monkeypatch.context() as m:
        m.setattr(tr.os, "replace", cut)
        with pytest.raises(Cut):
            tr._repair_one_jbrd(d / BROKEN, False)
    assert tr.read_md5_db(d / BROKEN) != "ab" * 16
    order(main, tr, d, {BROKEN: ["jpeg"]})
    assert answers_of(d.parent / "done.jsonl")[BROKEN]["original"] is False and tr._jpeg_named(d / BROKEN) == "ab" * 16


@pytest.mark.skipif(os.name != "nt", reason="Windows")
@pytest.mark.parametrize("own", [False, True])
@pytest.mark.parametrize("how", ["open", "changed"])
@pytest.mark.parametrize("name", [BROKEN, "packed, hidden.jxl"])
def test_the_lines_of_before_where_no_swap_was(made, tmp_path, monkeypatch, main, own, how, name):
    d = folder_of(made, tmp_path, name)
    f, jpeg = d / name, hashlib.md5((made / ("xmp.jpg" if name == BROKEN else "plain.jpg")).read_bytes()).hexdigest()
    (d / "checksums.md5").write_text(f"{'0' * 32}  other.jxl\n{jpeg}  {name}\n" + (f"{tr.md5_of_file(f)}  {name}{tr.JXL_SELF_HASH_SUFFIX}\n" if own else ""), "utf-8")
    before = sorted(lines_of(d))
    if how == "open":
        free = held(f, 3)
    else:
        free, real = (lambda: None), tr._append_checksum_line

        def append(*a, **k):
            r = real(*a, **k)
            if not f.read_bytes().endswith(b"free"):
                rewrite(f)
            return r
        monkeypatch.setattr(tr, "_append_checksum_line", append)
    try:
        assert order(main, tr, d, {name: ["jpeg", "camera"]})[0] == {name: ("left", how, [])}
    finally:
        free()
    assert sorted(lines_of(d)) == before


def test_lines_are_taken_back_in_one_step(tmp_path, monkeypatch):
    """A run ended in there leaves the file of before or the one after it, never one without the
    old lines; what is not of this JXL keeps its bytes, and the last of two equal lines goes."""
    db, f = tmp_path / "checksums.md5", tmp_path / "写真.jxl"
    old_, mine = f"{'a' * 32}  写真.jxl", f"{'b' * 32}  写真.jxl"
    db.write_bytes(f"# note\r\n{'c' * 32} *other.jxl\n{mine}\n{old_}\n{mine}\n{'d' * 32}  last.jxl".encode())
    was = db.read_bytes()
    with monkeypatch.context() as m:
        m.setattr(tr.os, "replace", lambda *a: (_ for _ in ()).throw(OSError(28, "full")))
        assert tr._take_back(f, [mine]) is False and db.read_bytes() == was
    assert tr._take_back(f, [mine]) and [x.name for x in tmp_path.iterdir()] == ["checksums.md5"]
    assert db.read_bytes().startswith(f"# note\r\n{'c' * 32} *other.jxl\n{'d' * 32}  last.jxl".encode())
    assert tr._checksum_lines_of(f) == [mine, old_] and tr.read_md5_db(f) == "a" * 32


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_lines_that_cannot_be_taken_back_are_named(made, tmp_path, monkeypatch, main):
    d = folder_of(made, tmp_path, "packed, hidden.jxl")
    tr.store_md5_db(d / "packed, hidden.jxl", hashlib.md5((made / "plain.jpg").read_bytes()).hexdigest())
    monkeypatch.setattr(tr, "_take_back", lambda *a: False)
    free = held(d / "packed, hidden.jxl", 3)
    try:
        order(main, tr, d, {"packed, hidden.jxl": ["camera"]})
    finally:
        free()
    x = answers_of(d.parent / "done.jsonl")["packed, hidden.jxl"]
    assert x["reason"] == "open" and "checksums.md5" in x["why"]


def test_the_leftover_of_a_killed_first_encode_goes_with_its_jxl(made, tmp_path, main):
    """Also in a job that deletes its sources: no later run plans that photo any more."""
    for script, src, more in ((TR, "plain.jpg", ["--sync"]), (REC, "master, shown.jxl", ["--sync", "--distance", "1", "--effort", "1", "--on-downgrade", "convert", "--no-preflight"])):
        for whole in (True, False):
            top = tmp_path / f"{script.stem} {whole}"
            (top / "src").mkdir(parents=True), (top / "out").mkdir()
            shutil.copy2(made / src, top / "src" / ("photo" + Path(src).suffix))
            data = (made / (PACK if script == TR else MASTER)).read_bytes()
            mine = old(top / "out" / f"{HEX}_photo.jxl.tmp", data if whole else data[:9000])
            other = old(top / "out" / f"{HEX}_gone.jxl.tmp", data)
            r = run(script, top / "src", top / "out", "--mode", "2", *more, "--delete-source", "--delete-confirm-off")
            assert r.returncode == 0 and (top / "out" / "photo.jxl").exists() and not list((top / "src").iterdir()), r.stdout + r.stderr
            assert not mine.exists() and other.exists(), r.stdout
            assert sentences(r.stdout) == (0, 0)
    # An encode that fails leaves it, and says so.
    top = tmp_path / "fails"
    (top / "src").mkdir(parents=True), (top / "out").mkdir()
    (top / "src" / "photo.jpg").write_bytes(b"\xff\xd8 no JPEG")
    mine = old(top / "out" / f"{HEX}_photo.jxl.tmp", data)
    r = run(TR, top / "src", top / "out", "--mode", "2", "--force-transcode")
    assert mine.exists() and not (top / "out" / "photo.jxl").exists() and sentences(r.stdout + r.stderr) == (1, 0), r.stdout


@pytest.mark.parametrize("policy", ["on", "auto"])
def test_the_look_and_the_press_agree_on_small_pictures(made, tmp_path, policy):
    d = folder_of(made, tmp_path, *OTHERS, "packed, hidden.jxl")
    out = tmp_path / "l.jsonl"
    before = everything(d)
    word = ["--refresh-explorer-thumbnails", "--explorer-thumbnail", policy]
    run(REC, d, *word, "--dry-run", "--answer", out)
    a = answers_of(out)
    assert everything(d) == before
    run(REC, d, *word, "--only", write_list(d, each(OTHERS, ["camera", "picture"])), "--answer", out)
    b = answers_of(out)
    for n in OTHERS:
        assert (a[n]["did"], a[n]["reason"], a[n]["state"].replace("would", "done")) == (b[n]["did"], b[n]["reason"], b[n]["state"]), n
    assert b["small, shown.jxl"]["reason"] == "small"


def test_cut_and_empty_files_are_damaged(made, tmp_path, main):
    d = folder_of(made, tmp_path, "packed, hidden.jxl", "master, hidden.jxl", "marks, broken.jxl")
    whole = {n: (d / n).read_bytes() for n in os.listdir(d)}
    cuts = {"empty.jxl": b"", "ten.jxl": whole["master, hidden.jxl"][:10], "nothing.jxl": bytes(3000), "text.jxl": b"no picture at all"}
    for n, b in whole.items():
        cuts["half " + n], cuts["head " + n] = b[:len(b) // 2], b[:40]
    for n, b in cuts.items():
        (d / n).write_bytes(b)
    may = each(cuts, ["jpeg", "camera", "picture"])
    a, b = order(main, tr, d, may)[0], order(main, rec, d, may)[0]
    for n in cuts:
        both = [x for x in (a[n], b[n]) if x[0] != "elsewhere"]
        assert both == [("left", "damaged", [])], (n, a[n], b[n])
    assert {n: (d / n).read_bytes() for n in cuts} == cuts


def test_marks_that_the_jpeg_itself_brought_are_not_ours(made, tmp_path, main):
    """A JPEG exported by us names its JXL in its own XMP: its archive is a good one."""
    d = tmp_path / NAME
    d.mkdir()
    j = tmp_path / "export.jpg"
    shutil.copy2(made / "xmp.jpg", j)
    tool("exiftool", "-q", "-overwrite_original", *MARKS, j)
    for n, more in (("plain.jxl", ["--compress_boxes=0"]), ("packed.jxl", [])):
        tool("cjxl", j, d / n, "--lossless_jpeg=1", "-e", "1", *more)
        assert jpeg_of(d / n) == j.read_bytes() and b"jxlphoto-src" in j.read_bytes()
        assert com._order_quick(d / n)["marks"] is False
    shutil.copy2(d / "plain.jxl", d / "ours too.jxl")
    tool("exiftool", "-q", "-overwrite_original", "-XMP-dc:Relation+=jxlphoto-src:fedcba9876543210", "ours too.jxl", cwd=d)
    com.reorder_jxl_boxes(d / "ours too.jxl")
    assert com._order_quick(d / "ours too.jxl")["marks"] is True
    for n in ("marks, broken.jxl", "marks, comes back.jxl"):
        assert com._order_quick(made / n)["marks"] is True
    for n in ("packed, hidden.jxl", "packed with XMP, hidden.jxl"):
        assert com._order_quick(made / n)["marks"] is False


def test_the_marks_of_a_jpeg_nobody_can_read_are_untold(made, tmp_path, monkeypatch):
    monkeypatch.setattr(com, "_jbrd_xmp_lengths", lambda b: None)
    q = com._order_quick(made / BROKEN)
    assert q["marks"] is None and q["untold"] == ["marks"]


def test_a_signed_file_keeps_its_marks_too(made, tmp_path, main):
    inner = bytes(16) + b"\3c2pa\0"
    jumd = struct.pack(">I4s", 8 + len(inner), b"jumd") + inner
    d = folder_of(made, tmp_path, BROKEN)
    (d / BROKEN).write_bytes((made / BROKEN).read_bytes() + struct.pack(">I4s", 8 + len(jumd), b"jumb") + jumd)
    before = everything(d)
    for may in (["jpeg"], ["jpeg", "camera"]):
        assert order(main, tr, d, {BROKEN: may})[0] == {BROKEN: ("left", "signed", [])}
    a = look(TR, d)[1][BROKEN]
    assert (a["state"], a["reason"]) == ("broken", "signed")
    code, said = main(tr, d, "--repair-jbrd")
    assert code == 1 and "signature" in said and everything(d) == before


@pytest.mark.parametrize("end", [(0xC0000409, b""), (3, b"terminate called"), (1, b"error: std::bad_alloc"), (1, b"JxlDecoder error: out of memory"), MemoryError(), OSError(1455, "paging file")])
def test_djxl_that_ends_for_want_of_memory_is_asked_again_alone(made, tmp_path, monkeypatch, main, end):
    d = folder_of(made, tmp_path, "packed, hidden.jxl")
    before, real, alone = everything(d), tr._run_to_memory, []

    def crowded(cmd, *a, **k):
        alone.append(tr._TURNS.alone)
        if tr._TURNS.alone and roomy:
            return real(cmd, *a, **k)
        if isinstance(end, Exception):
            raise end
        return subprocess.CompletedProcess(cmd, end[0], b"\xff\xd8 half", end[1])
    monkeypatch.setattr(tr, "_run_to_memory", crowded)
    roomy = False
    got = order(main, tr, d, {"packed, hidden.jxl": ["camera"]})[0]["packed, hidden.jxl"]
    assert got[0] == "unknown" and got[1] in ("tool", "memory") and any(alone) and everything(d) == before
    f = d / "packed, hidden.jxl"
    a = tr._answer_of(f, "broken", {"stat": tr._stat_identity(f)})
    assert a["state"] == "unread"
    roomy = True
    a = tr._answer_of(f, "broken", {"stat": tr._stat_identity(f)})
    assert a["state"] == "back"
    assert order(main, tr, d, {"packed, hidden.jxl": ["camera"]})[0] == {"packed, hidden.jxl": ("done", "", ["camera"])}


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_a_list_in_capitals_leaves_the_names(made, tmp_path, main):
    names = ["packed, hidden.jxl", "master, hidden.jxl"]
    d = folder_of(made, tmp_path, *names)
    tr.store_md5_db(d / names[0], hashlib.md5((made / "plain.jpg").read_bytes()).hexdigest())
    for mod, n in ((tr, names[0]), (rec, names[1])):
        assert order(main, mod, d, {n.upper(): ["camera"]})[0] == {n.upper(): ("done", "", ["camera"])}       # (it answers by the list's own name)
    assert sorted(os.listdir(d)) == sorted([*names, "checksums.md5"])
    assert tr.read_jxl_self_hash_db(d / names[0]) == tr.md5_of_file(d / names[0])


def test_marks_that_stayed_and_the_jpeg_beside_are_told(made, tmp_path, main):
    names = ["marks, comes back.jxl", BROKEN, "packed, hidden.jxl", "packed, shown.jxl", "master, hidden.jxl", "packed with XMP, hidden.jxl"]
    d = folder_of(made, tmp_path, *names)
    shutil.copy2(made / "plain.jpg", d / "packed, hidden.JPG")                    # its JPEG
    shutil.copy2(made / "xmp.jpg", d / "packed, shown.jpeg")                      # another one of that name
    for mod in (tr, rec):
        order(main, mod, d, each(names, ["jpeg", "camera"]))
        a = answers_of(d.parent / "done.jsonl")
        if mod is tr:
            assert {n: a[n]["marks"] for n in names} == {names[0]: True, BROKEN: False, names[2]: False, names[3]: False, names[4]: None, names[5]: False}
            assert {n: a[n]["jpeg_beside"] for n in names} == {names[0]: False, BROKEN: False, names[2]: True, names[3]: False, names[4]: None, names[5]: False}
        else:
            assert {a[n]["marks"] for n in names} == {None} == {a[n]["jpeg_beside"] for n in names}
    b = look(TR, d)[1]
    assert (b[names[0]]["marks"], b[names[2]]["marks"], b[names[2]]["jpeg_beside"], b[names[3]]["jpeg_beside"]) == (True, False, True, False)
    assert "marks" not in b[names[4]]
    q = look(TR, d, "--quick")[1]
    assert (q[names[2]]["jpeg_beside"], q[names[0]]["jpeg_beside"], q[names[4]]["jpeg_beside"]) == (None, False, None)      # one of its name is there, and was not read
    if os.name == "nt":
        free = held(d / "packed, hidden.JPG", 0)
        try:
            order(main, tr, d, {names[2]: ["jpeg"]})
        finally:
            free()
        assert answers_of(d.parent / "done.jsonl")[names[2]]["jpeg_beside"] is None


# --- after the second look ------------------------------------------------------------------------

def test_a_cut_packed_jpeg_is_damaged_everywhere(made, tmp_path, main):
    d = folder_of(made, tmp_path)
    for n in (BROKEN, "marks, comes back.jxl", "packed, hidden.jxl"):
        b = (made / n).read_bytes()
        (d / n).write_bytes(b[:len(b) * 7 // 10])
    before = everything(d)
    code, said = main(tr, d, "--repair-jbrd")
    said = " ".join(said.split())
    assert code == 1 and "NOT KNOWN" not in said and said.count("STILL BROKEN (it is damaged: no whole JXL any more") == 3
    a = look(TR, d)[1]
    for n in (BROKEN, "marks, comes back.jxl"):
        assert (a[n]["state"], a[n]["reason"]) == ("damaged", "cut")
    assert (a["packed, hidden.jxl"]["state"], a["packed, hidden.jxl"]["reason"]) == ("broken", "no_marks")
    assert {x[1] for x in order(main, tr, d, each(list(a), ["jpeg", "camera"]))[0].values()} == {"damaged"} and everything(d) == before


MASTER, PACK = "master, shown.jxl", "packed, shown.jxl"


@pytest.mark.parametrize("mod", [tr, rec])
@pytest.mark.parametrize("left,there,stays", [(MASTER, PACK, True), (PACK, MASTER, True), (MASTER, "lossy, hidden.jxl", False), (PACK, "packed, hidden.jxl", False), ("bare", PACK, True), ("bare", MASTER, False), ("cut " + MASTER, PACK, False), ("cut " + PACK, MASTER, False), ("held", MASTER, True), (MASTER, "nothing", True)])
def test_a_whole_leftover_goes_only_with_a_jxl_of_its_kind(made, tmp_path, caplog, mod, left, there, stays):
    """A master that has only its temp's name left, and a JPEG of that name packed there: the one
    is not the other. In the sweep before a run and in the one at its end."""
    d = folder_of(made, tmp_path)
    b = (made / left.replace("cut ", "")).read_bytes() if left not in ("bare", "held") else (made / MASTER).read_bytes()
    if left == "bare":
        b = b"".join(p if t == b"jxlc" else p[4:] for t, _, _, p in boxes(made / MASTER) if t in (b"jxlc", b"jxlp"))
    if left.startswith("cut"):
        b = b[:len(b) // 2]
    jxl = (made / there).read_bytes() if there != "nothing" else b""          # (an empty file of that name says nothing)
    caplog.set_level("INFO")
    for at_the_end in (False, True):
        caplog.clear()
        p = old(d / f"{HEX}_photo.jxl.tmp", b)
        (d / "photo.jxl").unlink(missing_ok=True)
        if not at_the_end:
            (d / "photo.jxl").write_bytes(jxl)
        free = held(p, 0) if left == "held" and os.name == "nt" else lambda: None
        try:
            mod._sweep_orphan_temps([d / "photo.jxl"])
            if at_the_end:
                (d / "photo.jxl").write_bytes(jxl)
            com._sweep_leftovers_again(mod._G)
            named = com._every_jxl(d)[2]
        finally:
            free()
        assert p.exists() == stays and sentences(caplog.text) == (int(stays), 0) and len(named) == int(stays), at_the_end


def test_a_master_that_is_only_a_leftover_outlives_the_nights(made, tmp_path):
    (tmp_path / "s").mkdir(), (tmp_path / "o").mkdir()
    shutil.copy2(made / "plain.jpg", tmp_path / "s" / "photo.jpg")
    p = old(tmp_path / "o" / f"{HEX}_photo.jxl.tmp", (made / MASTER).read_bytes())
    for _ in range(3):
        r = run(TR, tmp_path / "s", tmp_path / "o", "--mode", "2", "--sync")
        assert r.returncode == 0 and (tmp_path / "o" / "photo.jxl").exists() and p.exists() and sentences(r.stdout) == (1, 0), r.stdout
    assert look(TR, tmp_path / "o")[0]["leftovers"][0]["path"] == str(p)


ODD = {"a[xy]b.jxl": "axb.jxl", "[x].jxl": "x.jxl", "%f.jxl": "f.jxl", "100%d%%.jxl": "100.jxl", "@list.jxl": "list.jxl", "-delete_original!.jxl": "-.jxl", "-all=.jxl": "all.jxl", "#no line.jxl": "no line.jxl", "{a,b}.jxl": "a.jxl", " first.jxl": "first.jxl", "$1 & ^x;y~'`.jxl": "1.jxl"}


@pytest.mark.parametrize("script,name", [(TR, BROKEN), (TR, "packed, hidden.jxl"), (REC, "master, hidden.jxl")])
def test_a_name_reaches_only_its_own_file(made, tmp_path, script, name):
    """Beside each stands the file that it would mean as a pattern, a code or an option."""
    d = tmp_path / "-f [ab] 5%d @x"
    d.mkdir()
    for a, b in ODD.items():
        shutil.copy2(made / name, d / a), shutil.copy2(made / name, d / b)
    (d / "list.jxl.args").write_text("-all=\n", "utf-8")
    before = everything(d)
    may = ["camera", "picture"] if script == REC else ["jpeg", "camera"]
    got, r = press(script, d, each(ODD, may))
    want = ["camera", "picture"] if script == REC else ["jpeg", "camera"] if name == BROKEN else ["camera"]
    assert got == each(ODD, ("done", "", want)), r.stdout
    after = everything(d)
    assert set(after) == set(before) and {Path(f).name for f in before if after[f] != before[f]} == set(ODD)
    one = {hashlib.sha256((d / n).read_bytes()).hexdigest() for n in ODD}
    assert len(one) == 1                                        # each got the same, whatever it is called

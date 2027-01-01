"""A PNG's orNT: one byte that ImageMagick writes into every PNG, the turn of the
photo as EXIF numbers it (1: none). No JXL carries the chunk. When it says the turn
that the JXL says too, nothing is lost, and nobody has to hear of it; the log has
its line, and everything that keeps, sends a photo is as it was.

  the PNG holds                              the run's list, the window
  orNT 1, no EXIF or a usual one             nothing
  orNT 6 and an EXIF with 6                  nothing: the JXL is turned
  orNT 6 and no EXIF                         named: the turn is lost
  orNT 1 and an EXIF with 6                  named: the two do not agree
  orNT 1 and another chunk left out          named, with that chunk
  orNT of another length, or without sense   named

  the same, and the PNG was to be deleted    kept, as before, and named
  the same, and originals are sent           sent, as before, and named
"""
import json
import os
import shutil
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
Image = pytest.importorskip("PIL.Image")

pytestmark = pytest.mark.skipif(not all(shutil.which(t) for t in ("cjxl", "djxl", "exiftool")), reason="needs the tools")
FOLDER = "写真 [一時] 50%off"
SEND = ["--on-left-out", "send"]
DELETE = ["--delete-source", "--delete-confirm-off"]


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def exif(turn):
    return b"II*\0\x08\0\0\0\x01\0\x12\x01\x03\0\x01\0\0\0" + struct.pack("<HH", turn, 0) + b"\0\0\0\0"


def png(path, *extra):
    """A small photo whose PNG holds these chunks, before the picture's data."""
    path.parent.mkdir(parents=True, exist_ok=True)
    y, x = np.mgrid[0:48, 0:64]
    Image.fromarray(np.stack([x * 3, y * 4, x + y], -1).astype(np.uint8)).save(path)
    b = path.read_bytes()
    at = b.index(b"IDAT") - 4
    path.write_bytes(b[:at] + b"".join(chunk(k, d) for k, d in extra) + b[at:])
    return path


def run(tmp, src, *args):
    (tmp / "appdata").mkdir(exist_ok=True)
    env = {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp / "logs"), "JXLPHOTO_SETTINGS": "", "JXLPHOTO_JXL_THUMB": "0", "JXLPHOTO_NO_UPDATE_CHECK": "1",
           "APPDATA": str(tmp / "appdata"), "PYTHONIOENCODING": "utf-8", "COLUMNS": "400"}
    r = subprocess.run([sys.executable, str(REPO / "jxl_jpeg_transcoder.py"), str(src), "--force-convert", "--distance", "1", "--effort", "3", *map(str, args)],
                       check=False, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, stdin=subprocess.DEVNULL, timeout=600)
    out = r.stdout + r.stderr
    assert r.returncode == 0 and "Traceback" not in out, out[-4000:]
    return out


def summary(out):
    return json.loads(next(ln for ln in out.splitlines() if ln.startswith("##JXLSUM## "))[len("##JXLSUM## "):])


ONE, SIX = (b"orNT", b"\x01"), (b"orNT", b"\x06")
CASES = {
    "usual": ([ONE], None),
    "usual, and the EXIF too": ([(b"eXIf", exif(1)), ONE], None),
    "turned, and the EXIF too": ([(b"eXIf", exif(6)), SIX], None),
    "turned": ([SIX], "orNT"),
    "turned the other way in the EXIF": ([(b"eXIf", exif(8)), SIX], "orNT"),
    "usual, turned in the EXIF": ([(b"eXIf", exif(6)), ONE], "orNT"),
    "usual, and another chunk": ([ONE, (b"prVt", b"mine")], "prVt"),
    "two bytes": ([(b"orNT", b"\x01\x01")], "orNT"),
    "empty": ([(b"orNT", b"")], "orNT"),
    "nought": ([(b"orNT", b"\0")], "orNT"),
}


def test_only_a_turn_that_would_be_lost_is_named(tmp_path):
    src = tmp_path / FOLDER
    for name, (extra, _) in CASES.items():
        png(src / f"{name}.png", *extra)
    want = {f"{name}.png": said for name, (_, said) in CASES.items() if said}

    def named(s):
        got = {Path(e["file"]).name: e["reason"] for e in s["not_perfect"]}
        assert set(got) == set(want) and all(e["class"] == "metadata_left_out" for e in s["not_perfect"]) and not any("quiet" in e for e in s["not_perfect"]), got
        return got

    named(summary(run(tmp_path, src, "--mode", "1", "--dry-run", "--summary-json")))
    s = summary(run(tmp_path, src, "--mode", "1", "--summary-json"))
    got = named(s)
    assert all(want[n] in why for n, why in got.items()) and s["metadata_left_out"] == len(want)
    out = src / "converted_jxl"
    listed = (out / "jxlphoto_not_perfect.txt").read_text("utf-8")
    log = "\n".join(p.read_text("utf-8", errors="replace") for p in (tmp_path / "logs").rglob("*.log"))
    for name in CASES:
        lines = [ln for ln in log.splitlines() if "Not carried" in ln and f"| {name}.png |" in ln]
        assert lines and all(("WARNING" in ln) == (f"{name}.png" in want) for ln in lines), (name, lines)
        assert (f"{name}.png" in listed) == (f"{name}.png" in want)
        assert b"jxlphoto-leftout:metadata:ornt" in (out / f"{name}.jxl").read_bytes()          # what is written into the JXL is as it was
    named(summary(run(tmp_path, src, "--mode", "1", "--sync", "--summary-json")))               # all are there: their marks are read
    block = run(tmp_path, src, "--mode", "1", "--sync")
    block = block[block.index("Not a perfect output ("):]
    assert "turned.png" in block and "usual.png" not in block


@pytest.mark.parametrize("extra", [[ONE], [SIX]], ids=["usual", "turned"])
def test_a_png_that_was_to_be_deleted_stays_and_is_named(tmp_path, extra):
    p, clean = png(tmp_path / FOLDER / "a.png", *extra), png(tmp_path / FOLDER / "b.png")
    s = summary(run(tmp_path, p.parent, "--mode", "1", "--summary-json", *DELETE))
    assert p.exists() and not clean.exists()
    assert [(Path(e["file"]).name, "orNT" in e["reason"]) for e in s["not_perfect"]] == [("a.png", True)]


@pytest.mark.parametrize("extra", [[ONE], [SIX]], ids=["usual", "turned"])
def test_an_original_is_sent_as_before(tmp_path, extra):
    p = png(tmp_path / FOLDER / "a.png", *extra)
    was, there = p.read_bytes(), p.parent / "converted_jxl" / "a.png"
    for more in ((), ("--sync",)):                                                             # and the copy is not taken away again as one too many
        s = summary(run(tmp_path, p.parent, "--mode", "1", "--summary-json", *SEND, *more))
        assert p.exists() and there.read_bytes() == was and len(s["not_perfect"]) == 1, s


@pytest.mark.skipif(os.name != "nt", reason="the window is for Windows")
def test_the_window_has_nothing_to_say_of_it(tmp_path, monkeypatch):
    pytest.importorskip("imagecodecs")
    from gui import convert, library, memory, paths
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    if not paths.tool("magick"):
        pytest.skip("needs the tools")
    png(tmp_path / "in" / "usual.png", ONE)
    png(tmp_path / "in" / "turned.png", SIX)
    items = []
    for f in sorted((tmp_path / "in").iterdir()):
        items.append(library.Item(f.stem, str(f), "", f.stat().st_size))
        items[-1].read_facts()
    r = convert.Run(convert.Plan(items, "masters", {"d": 0.1, "e": 3, "verify": False}, str(tmp_path / "out")), lambda e: None)
    while r.busy:
        time.sleep(0.05)
    assert sorted(r.ok) == ["turned", "usual"] and [(n["name"], n["class"]) for n in r.notes] == [("turned.png", "metadata_left_out")]
    assert [i["name"] for i in memory.of_convert(r)["items"]] == ["turned.png"]                 # History: no dot, nothing to look at for the other

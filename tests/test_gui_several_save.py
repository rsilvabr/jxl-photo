"""The grid as a picture file (gui/several_save.py): every pixel the screen's, nothing of the photo's name in it, and never in the
place of anything else."""

# ruff: noqa: F811
import errno
import io
import json
import os
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")
Image = pytest.importorskip("PIL.Image")

from test_gui_deeper import app, night, picture, post, until, write  # noqa: F401
from test_gui_server import ask, wait_done
from test_gui_tiff import needs

from gui import dialogs, push, several_save
from gui import imaging as im

NAME = "Zebra Crossing 7431"


def body(i, **k):
    items = [["o", ""], ["o", "e4"], ["1", "e4"], ["j100", "e4"]]
    return {"id": i, "e": 7, "items": items, "says": [["Original", "as it is", "5 MB"], ["Original", "+4 stops", "5 MB"], ["JXL 1", "+4 stops", "≈ 1 MB"], ["JPEG 100", "+4 stops", "2 MB"]],
            "head": ["Cut-out at 200%", "All but the first brightened: +4 stops", "1,600 × 1,200", "JXL Photo · {libjxl} · effort 7"], "x": 600, "y": 500, "scale": 2, "w": 336, "h": 244, "name": "Comparison", "title": "Save", **k}


@pytest.fixture
def opened(app, tmp_path, monkeypatch):
    (tmp_path / "photos").mkdir()
    f = write(tmp_path / "photos" / f"{NAME}.tif", night(), iso=640, model="NIKON Z 7")
    app.open_paths([str(tmp_path / "photos")])
    wait_done(app.col)
    i = app.col.items[0].id
    post(app, "open", id=i)
    out = tmp_path / "out"
    out.mkdir()
    app.asked = []

    def pick(title, start, name):
        app.asked.append((title, start, name))
        return app.answer if app.answer is not None else os.path.join(start, name)
    app.answer = None
    monkeypatch.setattr(app.shell, "pick_save", pick, raising=False)
    monkeypatch.setattr(several_save, "_known", lambda which: str(out) if which == "pictures" else str(tmp_path / "docs"))
    (tmp_path / "docs").mkdir()
    return i, f, out


@needs
def test_every_pixel_is_the_screens(app, opened):
    i, _, _ = opened
    post(app, "several", id=i, e=7, items=body(i)["items"], view=[480, 400, 720, 600, 0], whole=False)
    until(lambda: app.several.quiet)
    data, at, (x0, y0, x1, y1) = several_save.picture_of(app, body(i))
    p, pic = app.compare.photos[i], Image.open(io.BytesIO(data))
    assert (pic.mode, pic.info.get("srgb"), x1 - x0, y1 - y0, len(at)) == ("RGB", 0, 240, 200, 4) and not (x0 + x1) // 2 - 600 and not (y0 + y1) // 2 - 500
    a = np.asarray(pic)
    for n, (k, how) in enumerate(body(i)["items"]):
        c = app.several.cuts[k, 7 if k == "1" else 0]
        whole = im.to8(im.to_srgb16(push.pushed(c.px, how)))[y0 - c.rect[1]:y1 - c.rect[1], x0 - c.rect[0]:x1 - c.rect[0]]
        if k == "o":
            q = im.Shown(im.to_srgb16(push.pushed(p.px, how))).levels[0]
            assert np.array_equal(whole, q[y0:y1, x0:x1])
        x, y = at[n]
        assert np.array_equal(a[y:y + 400, x:x + 480], np.repeat(np.repeat(whole, 2, 0), 2, 1)), (k, how)
    colours = {tuple(c) for c in a[:, :, :3].reshape(-1, 3)[::7]}
    assert several_save.AMBER in colours and several_save.WHITE in colours


@needs
def test_nothing_of_the_photo_is_told(app, opened):
    i, f, out = opened
    r = post(app, "several_save", **body(i))
    saved = out / r["name"]
    data = saved.read_bytes()
    assert r == {"name": saved.name, "photos": False} and saved.name.startswith("Comparison 20") and saved.name.endswith(".png")
    for word in (NAME, "Zebra", "7431", "NIKON", "Capture One", "photos", str(f.parent), "640", "exif", "eXIf", "tIME"):
        assert word.encode() not in data and word.encode("utf-16-le") not in data, word
    kinds, at = [], 8
    while at < len(data):
        n = int.from_bytes(data[at:at + 4], "big")
        kinds.append(data[at + 4:at + 8])
        at += n + 12
    assert set(kinds) == {b"IHDR", b"sRGB", b"tEXt", b"IDAT", b"IEND"} and several_save.ours(saved)
    assert app.settings["save_in"] == str(out) and app.several.saved == str(saved)
    assert post(app, "several_save", **body(i))["name"] == saved.name[:-4] + " (2).png"      # the second one gets another name by itself


@needs
def test_a_photo_is_never_replaced(app, opened, tmp_path):
    i, f, out = opened
    before = f.read_bytes()
    png = tmp_path / "photos" / "other.png"
    Image.fromarray(np.zeros((8, 8, 3), np.uint8)).save(png)
    was = png.read_bytes()
    app.answer = str(png)                                                  # Windows asked, and somebody said yes
    st, r = ask(app, "POST", "/api/several_save", body(i))
    assert st == 409 and b"sv.not_over" in r and png.read_bytes() == was
    app.answer = str(f)                                                    # any other ending gets .png behind it
    assert post(app, "several_save", **body(i))["name"] == f"{NAME}.tif.png" and f.read_bytes() == before
    st, r = ask(app, "POST", "/api/several_save", {**body(i), "x": 700})
    assert st == 200                                                       # one of its own is replaced
    app.answer = str(tmp_path / "photos")
    assert ask(app, "POST", "/api/several_save", body(i))[0] == 200 and (tmp_path / "photos").is_dir()      # (a name without an ending)
    app.answer = ""
    assert post(app, "several_save", **body(i)) == {"cancelled": True}
    assert sorted(x.name for x in out.iterdir()) == [] and not list(tmp_path.rglob("*.tmp"))


@needs
def test_where_it_begins_and_what_is_said_of_photos(app, opened, tmp_path):
    i, _, out = opened
    app.settings["save_in"] = str(tmp_path / "photos")                     # the last folder is the photos' own by now
    post(app, "several_save", **body(i))
    assert app.asked[-1][1] == str(tmp_path / "docs")
    app.settings["save_in"] = str(tmp_path / "gone")
    post(app, "several_save", **body(i))
    assert app.asked[-1][1] == str(out)
    app.answer = str(tmp_path / "photos" / "x.png")
    assert post(app, "several_save", **body(i))["photos"] is True
    (tmp_path / "third").mkdir()
    (tmp_path / "third" / "a.jpg").write_bytes(b"x")
    app.answer = str(tmp_path / "third" / "x.png")
    assert post(app, "several_save", **body(i))["photos"] is True
    app.answer = str(out / "x.png")
    assert post(app, "several_save", **body(i))["photos"] is False         # (beside another comparison)


@needs
def test_moving_on_while_it_saves_is_no_failure(app, opened, monkeypatch):
    """Another place, another push, another photo in the midst of it: what was on the screen at the press is saved."""
    i, _, out = opened

    monkeypatch.setattr(app.compare, "prefetch", False)
    real, n = app.compare.encode_piece, []

    def slow(*a):
        n.append(1)
        time.sleep(0.5)
        return real(*a)
    monkeypatch.setattr(app.compare, "encode_piece", slow)
    got = []
    t = threading.Thread(target=lambda: got.append(ask(app, "POST", "/api/several_save", body(i, x=300, y=900))))
    t.start()
    until(lambda: n, 20)
    post(app, "several", id=i, e=7, items=[["o", "e"], ["2", "e"]], view=[1200, 100, 1400, 300, 0], whole=False)
    post(app, "several", do="rest", id=i)
    app.compare.forget()
    t.join(60)
    assert got and got[0][0] == 200, got
    want = np.asarray(Image.open(out / json.loads(got[0][1])["name"]))
    data = several_save.picture_of(app, body(i, x=300, y=900))[0]
    assert np.array_equal(want, np.asarray(Image.open(io.BytesIO(data))))


@needs
def test_no_photo_of_the_folder_is_opened(app, opened, tmp_path, monkeypatch):
    """To say that it lies among photos their names are enough: opening one may fetch it from a cloud."""
    i, _, _ = opened
    there = tmp_path / "third"
    there.mkdir()
    for n in ("a.jpg", "b.png", "c.tif"):
        (there / n).write_bytes(b"x")
    app.answer = str(there / "x.png")
    touched, real = [], open

    def seen(p, *a, **k):
        if str(p).startswith(str(there)):
            touched.append(os.path.basename(str(p)))
        return real(p, *a, **k)
    monkeypatch.setattr("builtins.open", seen)
    monkeypatch.setattr(os.path, "samefile", lambda *a: pytest.fail("a file is opened for that"))
    assert post(app, "several_save", **body(i))["photos"] is True
    assert not [n for n in touched if n in ("a.jpg", "b.png", "c.tif")]


def test_a_picture_with_japanese_words():
    """The window speaks Japanese: its letters are not in the usual font, and a line without spaces breaks too."""
    a = np.zeros((200, 240, 3), np.uint8)
    says = [("元の写真", "+4 段 · シャドウ", "24 MB"), ("JXL 0.1", "+4 段", "≈ 2 MB")]
    out, _ = several_save.compose([(a, "e4", False), (a, "e4", True)], 2, says, ["200%の切り抜き", "長い説明" * 30, "8,256 × 5,504", "JXL Photo"])
    f = several_save._font(40, True, "元")
    empty = [several_save._font(40, True, "元").getmask(c).getbbox() for c in "元の写真"]
    assert all(empty) and len({bytes(f.getmask(c)) for c in "元の写真"}) == 4      # (a font without them draws the same box for each)
    p = np.asarray(out)
    assert (p[:, -several_save.EDGE + 2:] == 20).all()


def test_a_full_disk_and_a_folder_that_is_gone(tmp_path, monkeypatch):
    from gui.calls import Problem
    ok = several_save.png(Image.new("RGB", (4, 4)))
    old = several_save.write(str(tmp_path / "a.png"), ok)
    real = open

    class Full:
        def __init__(self, f):
            self.f = f

        def __enter__(self):
            return self

        def __exit__(self, *a):
            self.f.close()

        def write(self, b):
            self.f.write(b[:10])
            raise OSError(errno.ENOSPC, "No space left on device")
    monkeypatch.setattr("builtins.open", lambda p, m="r", *a, **k: Full(real(p, m)) if m == "xb" else real(p, m, *a, **k))
    for name in ("a.png", "b.png"):
        with pytest.raises(Problem) as e:
            several_save.write(str(tmp_path / name), ok)
        assert e.value.key == "sv.no_room"
    monkeypatch.undo()
    assert [x.name for x in tmp_path.iterdir()] == ["a.png"] and Path(old).read_bytes() == ok
    with pytest.raises(Problem) as e:
        several_save.write(str(tmp_path / "gone" / "a.png"), ok)
    assert e.value.key == "sv.not_saved"


def test_what_is_one_of_its_own(tmp_path):
    for n, data in enumerate((b"", b"\x89PNG", b"II*\0", b"\x89PNG\r\n\x1a\n" + b"\0" * 5, b"\x89PNG\r\n\x1a\n" + b"\xff" * 40)):
        (tmp_path / f"{n}").write_bytes(data)
        assert not several_save.ours(tmp_path / f"{n}")
    assert not several_save.ours(tmp_path / "none") and not several_save.ours(tmp_path)


def test_long_words_stay_in_their_place():
    a = np.zeros((200, 240, 3), np.uint8)
    says = [("JPEG 100", "+4 stops · Sombras levantadas", "≈ 1.234 MB · 8 bits")] * 5
    out, at = several_save.compose([(a, "e4", False)] * 5, 2, says, ["Recorte " * 30, "Todas " * 40, "tamanhos " * 40, "x"])
    p = np.asarray(out)
    assert out.width == 3 * 480 + 2 * several_save.GAP + 2 * several_save.EDGE and len(at) == 5
    assert (p[:, :several_save.EDGE - 2] == 20).all() and (p[:, -several_save.EDGE + 2:] == 20).all()
    x = several_save.EDGE + 480
    assert (p[at[0][1] - 40:at[0][1], x + 1:x + several_save.GAP - 1] == 20).all()      # nothing runs into the next one


@pytest.mark.skipif(sys.platform != "win32", reason="Windows' own dialog")
def test_windows_dialog_is_made_ready(tmp_path):
    """Not shown: only what it would show."""
    import ctypes
    import threading
    said = []

    def go():
        dialogs.ole32.CoInitializeEx(None, 2)
        d = dialogs._save_dialog("Save", str(tmp_path), "Comparação 2026-12-29.png")
        name, opts = ctypes.c_wchar_p(), ctypes.wintypes.DWORD()
        dialogs.call(d, 16, ctypes.byref(name), types=(ctypes.POINTER(ctypes.c_wchar_p),))
        dialogs.call(d, 10, ctypes.byref(opts), types=(ctypes.POINTER(ctypes.wintypes.DWORD),))
        folder = ctypes.c_void_p()
        dialogs.call(d, 13, ctypes.byref(folder), types=(ctypes.POINTER(ctypes.c_void_p),))
        said.extend([name.value, bool(opts.value & 2), dialogs.item_path(folder)])
    t = threading.Thread(target=go)
    t.start()
    t.join(20)
    assert said and said[0].startswith("Comparação 2026-12-29") and said[1] and os.path.samefile(said[2], tmp_path)


def test_free_names(tmp_path):
    a = several_save.free_name(str(tmp_path), 'Com<par>:"/\\|?*ison\n')
    assert a.startswith("Comparison 20") and a.endswith(".png")
    (tmp_path / a).write_bytes(b"")
    assert several_save.free_name(str(tmp_path), "Comparison") == a[:-4] + " (2).png"
    assert several_save.free_name("", "...").startswith("Comparison ")

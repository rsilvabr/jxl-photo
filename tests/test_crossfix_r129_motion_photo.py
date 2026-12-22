"""Round 129 (2.31.3-dev3), #1125: a Motion Photo whose video is longer than a
lossless archive can hold (4,260,096 bytes after the picture, the largest
number the JXL format's field takes). No video was ever lost without a word;
what it is called and what the run advises was wrong."""
import struct

import numpy as np
import pytest

from _r128_helpers import HOSTILE, load, needs_tools, run

imagecodecs = pytest.importorskip("imagecodecs")
LIMIT = 4_260_096
_Y, _X = np.mgrid[0:240, 0:320]
PLAIN = imagecodecs.jpeg_encode(np.stack([_X % 256, _Y, (_X + _Y) % 256], -1).astype(np.uint8),
                                level=92)
_XMP = (b"http://ns.adobe.com/xap/1.0/\0<x:xmpmeta xmlns:x='adobe:ns:meta/'><rdf:RDF "
        b"xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'><rdf:Description "
        b"rdf:about='' xmlns:GCamera='http://ns.google.com/photos/1.0/camera/' "
        b"GCamera:MotionPhoto='1' GCamera:MotionPhotoVersion='1'/></rdf:RDF></x:xmpmeta>")
NAME = "PXL_写真 (1) 5%.jpg"


def motion(tail, more=b""):
    """A JPEG with `tail` bytes of video after its picture; `more`: segments."""
    video = b"\0\0\0\x18ftypmp42\0\0\0\0mp42isom"
    video += np.random.default_rng(3).integers(0, 256, tail - len(video), np.uint8).tobytes()
    return (PLAIN[:2] + b"\xff\xe1" + struct.pack(">H", len(_XMP) + 2) + _XMP + more
            + PLAIN[2:] + video)


def go(tmp, tail, *args, delete=True, more=b""):
    """One run over a Motion Photo and a plain JPEG: (exit, output, folder of
    the sources, folder of the outputs)."""
    a, o = tmp / HOSTILE / "in", tmp / HOSTILE / "out"
    a.mkdir(parents=True)
    (a / NAME).write_bytes(motion(tail, more))
    (a / "plain.jpg").write_bytes(PLAIN)
    rc, out = run(tmp, "jxl_jpeg_transcoder", a, o, "--mode", "0", "--workers", "2",
                  *(["--delete-source", "--delete-confirm-off"] if delete else []), *args)
    return rc, out, a, o


ROUTES = {"default": (), "transcode": ("--force-transcode",),
          "d0": ("--force-convert", "--from-jpeg", "--distance", "0")}


@needs_tools
@pytest.mark.parametrize("route", sorted(ROUTES))
def test_a_short_video_is_archived_bit_for_bit(tmp_path, route):
    rc, out, a, o = go(tmp_path, 1_000_000, *ROUTES[route])
    assert rc == 0 and not (a / NAME).exists(), out[-3000:]
    rc, out = run(tmp_path, "jxl_jpeg_transcoder", o, tmp_path / "back", "--mode", "0",
                  "--from-jxl")
    (back,) = (tmp_path / "back").rglob("PXL_*.jpg")
    assert back.read_bytes() == motion(1_000_000)


@needs_tools
@pytest.mark.parametrize("route", sorted(ROUTES))
def test_a_long_video_is_an_error_and_the_jpeg_stays(tmp_path, route):
    rc, out, a, o = go(tmp_path, 6_000_000, *ROUTES[route])
    assert rc == 1 and (a / NAME).read_bytes() == motion(6_000_000)
    assert [p.name for p in o.rglob("*.jxl")] == ["plain.jxl"] and not (a / "plain.jpg").exists()
    assert "6,000,000 bytes after its picture" in out and "4,260,096" in out, out[-3000:]
    assert "not supported" in out


@needs_tools
@pytest.mark.parametrize("tail,fits", [(LIMIT, True), (LIMIT + 1, False)])
def test_the_limit_to_the_byte(tmp_path, tail, fits):
    """cjxl's own answer and the toolkit's number are the same."""
    rc, out, a, o = go(tmp_path, tail)
    assert (rc == 0) == fits and (a / NAME).exists() != fits, out[-3000:]
    f = tmp_path / "x.jpg"
    f.write_bytes(motion(tail))
    assert load("jxl_jpeg_transcoder")._jpeg_tail_too_long(f) == (None if fits else tail)


@needs_tools
@pytest.mark.parametrize("policy", ["complete", "all"])
@pytest.mark.parametrize("delete", [False, True])
def test_its_original_is_sent(tmp_path, policy, delete):
    """"complete" promises a folder with every photo: this one was called an
    environment error and left out."""
    rc, out, a, o = go(tmp_path, 6_000_000, "--on-imperfect", policy, delete=delete)
    assert rc == 1 and (a / NAME).exists()
    assert (o / NAME).read_bytes() == motion(6_000_000), out[-3000:]


@needs_tools
@pytest.mark.parametrize("tail,more", [(1_000_000, b""), (6_000_000, b""),
                                       (6_000_000, b"\xff\xfe\0\x0bA comment")],
                         ids=["short", "long", "long_with_a_comment"])
def test_the_lossy_route_advises_what_is_possible(tmp_path, tail, more):
    rc, out, a, o = go(tmp_path, tail, "--force-convert", "--from-jpeg", "--distance", "1",
                       more=more)
    assert (a / NAME).exists() and len(list(o.rglob("*.jxl"))) == 2, out[-3000:]
    lines = [x for x in out.splitlines() if "PXL_" in x and ("Not carried" in x or "KEEP" in x)]
    assert len(lines) >= 2, out[-3000:]
    for x in lines:
        assert ("--force-transcode" in x) == (tail < LIMIT), x
        assert ("no JXL can: 6,000,000 bytes" in x) == (tail > LIMIT), x


def test_the_hint_in_every_message(tmp_path, monkeypatch):
    """The four texts that named --force-transcode, on a long and on a short
    tail."""
    m = load("jxl_jpeg_transcoder")
    said = []
    monkeypatch.setattr(m, "_jbrd_box_state", lambda p: False)
    monkeypatch.setattr(m.logger, "warning", lambda msg, *a: said.append(msg))
    monkeypatch.setattr(m, "_jpeg_left_out", lambda p: ["a comment"])
    jxl = tmp_path / "x.jxl"
    for tail, long in ((9000, False), (LIMIT + 1, True)):
        j = tmp_path / f"{tail}.jpg"
        j.write_bytes(motion(tail))
        for gain in (None, "a gain map"):
            monkeypatch.setattr(m, "_jpeg_gain_map", lambda p, g=gain: g)
            said.clear()
            m._note_jpeg_left_out(j, jxl)
            texts = [t for t in said] + [m._segments_keep_reason(j, jxl),
                                         m._jpeg_trailer_keep_reason(j, jxl)]
            if gain:
                texts.append(m._gain_map_keep_reason(j, jxl))
            assert len(said) == 1 and all(texts)
            for t in texts:
                assert ("--force-transcode" in t) != long and ("no JXL can" in t) == long, t


def test_only_the_lossless_route_calls_it_not_supported(tmp_path, monkeypatch):
    """A lossy encode that fails did not fail for the video: the environment,
    which the next run may mend, never "not supported"."""
    m = load("jxl_jpeg_transcoder")
    got = []
    monkeypatch.setattr(m, "_image_damage", lambda p: None)
    monkeypatch.setattr(m, "_note_not_perfect", lambda src, cls, *a, **k: got.append(cls))
    j = tmp_path / "x.jpg"
    j.write_bytes(motion(LIMIT + 1))
    m._note_encode_failure(j, RuntimeError("cjxl: out of memory"), None, lossless=False)
    assert got == []
    m._note_encode_failure(j, RuntimeError("cjxl: failed"), None)
    assert got == [m.NP_UNSUPPORTED]
    assert m._jpeg_tail_too_long(tmp_path / "gone.jpg") is None
    j.write_bytes(PLAIN[:200])
    assert m._jpeg_tail_too_long(j) is None

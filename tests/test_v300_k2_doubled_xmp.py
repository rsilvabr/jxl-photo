#!/usr/bin/env python3
"""3.0.0-dev2 (K2): a photo whose XMP names a property twice (Canon's DPP and
others write the EXIF of the photo and of its thumbnail under one name).

ExifTool reads such an XMP and leaves every edit of it out, with exit 0: the
recompressor's new JXL had none of its marks, and the run said "does not carry
its integrity record". Two equal values are now kept once; for two different
ones no program's choice is another's (measured 2026-12-23: Windows and
ImageMagick show the first, ExifTool the last Rating), so that file stays an
error, with its reason.

Another checkout can be tested: JXLPHOTO_SCRIPTS_UNDER_TEST.
"""
import hashlib
import shutil

import pytest

from _r128_helpers import FIXTURES, HOSTILE, load, needs_tools, relation, run, summary
from _r130_helpers import FAST, holds, pixels, scene

REC, TRA = "jxl_recompressor", "jxl_jpeg_transcoder"
SMALLER = (*FAST, "--mode", "0", "--distance", "1", "--jbrd-policy", "convert",
           "--on-regeneration", "convert", "--no-keep-smaller", "--summary-json")
NS = ("xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#' "
      "xmlns:xmp='http://ns.adobe.com/xap/1.0/' xmlns:exif='http://ns.adobe.com/exif/1.0/' "
      "xmlns:dc='http://purl.org/dc/elements/1.1/' "
      "xmlns:xmpMM='http://ns.adobe.com/xap/1.0/mm/' "
      "xmlns:stEvt='http://ns.adobe.com/xap/1.0/sType/ResourceEvent#' "
      "xmlns:stRef='http://ns.adobe.com/xap/1.0/sType/ResourceRef#'")


def packet(*descriptions):
    return ("<?xpacket begin='\ufeff' id='W5M0MpCehiHzreSzNTczkc9d'?><x:xmpmeta "
            f"xmlns:x='adobe:ns:meta/'><rdf:RDF {NS}>" + "".join(descriptions)
            + "</rdf:RDF></x:xmpmeta><?xpacket end='r'?>")


def d(body, attrs=""):
    return f"<rdf:Description rdf:about='' {attrs}>{body}</rdf:Description>"


SAME = {
    "as elements": packet(d("<exif:Make>写真 A&amp;B</exif:Make><exif:XResolution>350</exif:XResolution>"
                            "<exif:Make>写真 A&amp;B</exif:Make><exif:XResolution>350</exif:XResolution>")),
    "as attributes": packet(d("", "xmp:Rating='3'"), d("", "xmp:Rating='3'")),
    "an attribute and an element": packet(d("<xmp:Rating>3</xmp:Rating>", "xmp:Rating='3'")),
    "a list": packet(*[d("<dc:subject><rdf:Bag><rdf:li>a</rdf:li><rdf:li>a</rdf:li></rdf:Bag>"
                         "</dc:subject>")] * 2),
}
FROM = ("<xmpMM:DerivedFrom rdf:parseType='Resource'><stRef:documentID>1</stRef:documentID>"
        "<stRef:instanceID>2</stRef:instanceID></xmpMM:DerivedFrom>")
BAG = ("<dc:subject><rdf:Bag><rdf:li>Garten</rdf:li><rdf:li>Haus</rdf:li></rdf:Bag>"
       "</dc:subject>")
DIFFERENT = {
    "as elements": (packet(d("<xmp:Rating>1</xmp:Rating><xmp:Rating>5</xmp:Rating>")),
                    "xmp:Rating twice ('1' and '5')"),
    "as attributes": (packet(d("", "xmp:Rating='1'"), d("", "xmp:Rating='5'")),
                      "xmp:Rating twice ('1' and '5')"),
    # the first property ExifTool names agrees, a later one does not
    "one of two": (packet(d("<exif:Make>A</exif:Make><exif:Make>A</exif:Make>"
                            "<exif:Model>X</exif:Model><exif:Model>Y</exif:Model>")),
                   "exif:Model twice ('X' and 'Y')"),
    "in a structure": (packet(d("<xmpMM:DerivedFrom rdf:parseType='Resource'>"
                                "<stRef:documentID>1</stRef:documentID>"
                                "<stRef:documentID>2</stRef:documentID></xmpMM:DerivedFrom>")),
                       "stRef:documentID twice ('1' and '2')"),
    # one value, but the metadata check reads the two as a list
    "the same in a structure": (packet(d("<xmpMM:DerivedFrom rdf:parseType='Resource'>"
                                         "<stRef:documentID>1</stRef:documentID>"
                                         "<stRef:documentID>1</stRef:documentID>"
                                         "</xmpMM:DerivedFrom>")),
                                "stRef:documentID twice, with the same value"),
    "a structure twice": (packet(d(FROM * 2)), "xmpMM:DerivedFrom twice, with the same value"),
    "a structure in two forms": (packet(d(FROM), d(
        "<xmpMM:DerivedFrom><rdf:Description stRef:instanceID='2' stRef:documentID='1'/>"
        "</xmpMM:DerivedFrom>")), "xmpMM:DerivedFrom twice, with the same value"),
    "two structures": (packet(d(FROM), d(FROM.replace(">2<", ">3<"))),
                       "xmpMM:DerivedFrom twice ('2' and '3')"),
    "a history twice": (packet(*[d(
        "<xmpMM:History><rdf:Seq><rdf:li rdf:parseType='Resource'><stEvt:action>saved</stEvt:action>"
        "</rdf:li></rdf:Seq></xmpMM:History>")] * 2), "xmpMM:History twice, with the same value"),
    "a list in another order": (packet(d(BAG), d(BAG.replace("Garten", "x").replace(
        "Haus", "Garten").replace("x", "Haus"))), "dc:subject twice ('Garten' and 'Haus')"),
}


def jpeg(path, xmp, seed=1):
    from PIL import Image
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(pixels(scene(seed), 8)).save(path, quality=92, xmp=xmp.encode("utf-8"))
    return path


def smaller(tmp, *more, options=SMALLER, code=0):
    """The JPEGs of <tmp>/in packed, then the smaller copies of the JXLs."""
    lib = tmp / HOSTILE
    rc, out = run(tmp, TRA, lib / "in", lib / "jxl", "--force-transcode", "--mode", "0")
    assert rc == 0, out[-2000:]
    rc, out = run(tmp, REC, lib / "jxl", lib / "out", *options, *more)
    assert rc == code, out[-3000:]
    return lib, out


@needs_tools
@pytest.mark.parametrize("case", SAME)
def test_the_same_value_twice_is_kept_once(tmp_path, case):
    jpeg(tmp_path / HOSTILE / "in" / "写真 [1].jpg", SAME[case])
    lib, out = smaller(tmp_path)
    s = summary(out)
    assert (s["ok"], s["errors"], s["not_perfect"]) == (1, 0, []), out[-3000:]
    new = lib / "out" / "写真 [1].jxl"
    assert holds(new) == 1
    marks = relation(new)
    assert sum(m.startswith("jxlphoto-codesum:") for m in marks) == 1, marks
    # every property of the source is there, each once
    com = load("jxl_photo_common")
    rec = load(REC)
    was, now = (com._xmp_text_map(com._xmp_packets(rec, "jxl", str(f), {}))[0]
                for f in (lib / "jxl" / "写真 [1].jxl", new))
    assert was == {k: v for k, v in now.items() if k in was}, (was, now)
    assert com._xmp_doubled_values(com._xmp_packets(rec, "jxl", str(new), {})) == ""


@needs_tools
@pytest.mark.parametrize("case", DIFFERENT)
def test_two_different_values_are_an_error_with_its_reason(tmp_path, case):
    xmp, words = DIFFERENT[case]
    jpeg(tmp_path / HOSTILE / "in" / "a.jpg", xmp)
    jpeg(tmp_path / HOSTILE / "in" / "b.jpg", packet(d("<xmp:Rating>4</xmp:Rating>")), 2)
    lib, out = smaller(tmp_path, code=1)
    s = summary(out)
    assert (s["ok"], s["errors"]) == (1, 1), out[-3000:]
    why = str(s["failures"]).replace("\\", "")
    assert words in why, why
    assert ("nothing is lost" in why) is ("with the same value" in words)
    assert "integrity record" not in out and "bug of the toolkit" not in out
    assert [f.name for f in (lib / "out").glob("*.jxl")] == ["b.jxl"]


@needs_tools
def test_the_copy_the_window_makes_and_one_in_place(tmp_path):
    jpeg(tmp_path / HOSTILE / "in" / "a.jpg", SAME["as elements"])
    lib, out = smaller(tmp_path, "--output-icc", "sRGB", "--resize-long", "100",
                       "--sharpen", "screen")
    assert summary(out)["ok"] == 1 and "KEEP" not in out, out[-2000:]
    rc, out = run(tmp_path, REC, lib / "out", "--mode", "8", *FAST, "--distance", "2",
                  "--on-regeneration", "convert", "--on-unknown", "convert",
                  "--delete-confirm-off", "--summary-json")
    assert rc == 0, out[-2000:]


@needs_tools
def test_an_xmp_that_names_everything_once_is_written_as_before(tmp_path, monkeypatch):
    """ExifTool gets the very commands it got: no -m, no second run."""
    jpeg(tmp_path / HOSTILE / "in" / "a.jpg", packet(d("<xmp:Rating>4</xmp:Rating>")))
    lib, out = smaller(tmp_path)
    assert "twice" not in out and summary(out)["ok"] == 1
    rec = load(REC)

    class R:
        stderr = b"Warning: [minor] Something else in XMP - C:/Duplicate XMP property: x/a.jxl"
        stdout = ""
    assert rec._doubled_xmp(R, "C:\\Duplicate XMP property: x\\a.jxl") == ""


@needs_tools
@pytest.mark.skipif(not (FIXTURES / "JPEG_varied").is_dir(), reason="needs the real JPEGs")
@pytest.mark.parametrize("name", ["prog422__2016EndYearParty (7).JPG",
                                  "prog444__Aniversario Itaercio 056.jpg"])
def test_the_two_real_photos(tmp_path, name):
    src = FIXTURES / "JPEG_varied" / name
    before = hashlib.sha256(src.read_bytes()).hexdigest()
    (tmp_path / HOSTILE / "in").mkdir(parents=True)
    shutil.copy(src, tmp_path / HOSTILE / "in" / name)
    _lib, out = smaller(tmp_path)
    s = summary(out)
    assert (s["ok"], s["errors"], s["not_perfect"]) == (1, 0, []), out[-3000:]
    assert hashlib.sha256(src.read_bytes()).hexdigest() == before

"""Round 125 (2.31.2-dev1): the whole-series review's blocker and minors, the
distance record, the derivative advice.

- B1 (the owner's call: REFUSE): `--strip` (or STRIP_METADATA) with a delete
  is refused by the encoder, exit 2, as the decoder refuses `--none
  --delete-source`; the wizard's "Strip metadata" conflicts with Delete
  originals; the encoder's metadata gate keeps a TIFF under strip (S2).
- m2: a TIFF with TWO things the encoder does not carry (layers and DNG
  private data) converts and is kept, its "Not carried" line names both.
- m3: the recompressor's multi-page in-place swap reads the tag box and its
  mark again, as the single-file swap does.
- m4: "Metadata left out" names the real reason for layers and DNG data.
- The encode record names the distance cjxl really encodes at (a lossy
  distance below the installed cjxl's floor is the floor), in the encoder,
  the recompressor and the transcoder; MASTER_MAX_DISTANCE compares the same.
- A derivative run's "got NO derivative" names the option for each reason
  (--jbrd-policy convert for a JPEG archive); the wizard does not end a run
  that skipped every file as a plain success.
- The fix pass after round 125's check (`test_fix_*`): MASTER_MAX_DISTANCE
  judges an existing master's RECORDED distance through the same floor (an
  old d=0.01 and a new d=0.05 of one encode get one answer, B1), says so
  when the limit is below the floor, and an unknown cjxl version records the
  distance asked (m1). Those that change behaviour fail on 0c83ebc.

Hostile folder and file names; REAL cjxl, djxl and exiftool where a file is
written (skipped without them). Each test that changes behaviour fails
against v2.31.1 (JXLPHOTO_SCRIPTS_UNDER_TEST=<a git archive of it>).
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import tifffile

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or REPO)
HOSTILE = "190815_Film_伊豆沼_夏 [FINAL] 50%"
NAME = "a [1] 50%off.tif"
_TOOLS = ("cjxl", "djxl", "exiftool")
needs_tools = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                 reason=f"needs {', '.join(_TOOLS)} on PATH")
_MODS = {}


def _load(name):
    if name not in _MODS:
        sys.path.insert(0, str(SCRIPTS))
        try:
            spec = importlib.util.spec_from_file_location(f"r125_{name}",
                                                          str(SCRIPTS / f"{name}.py"))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        finally:
            sys.path.remove(str(SCRIPTS))
        _MODS[name] = mod
    return _MODS[name]


def _env(tmp):
    (tmp / "appdata").mkdir(exist_ok=True)
    return {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp / "logs"), "JXLPHOTO_SETTINGS": "",
            "JXLPHOTO_JXL_THUMB": "0", "JXLPHOTO_NO_UPDATE_CHECK": "1",
            "APPDATA": str(tmp / "appdata"), "PYTHONIOENCODING": "utf-8",
            "COLUMNS": "400"}


def _run(tmp, script, *args, launcher=None, timeout=900):
    cmd = ([sys.executable, str(launcher), str(SCRIPTS)] if launcher
           else [sys.executable, str(SCRIPTS / script)])
    r = subprocess.run(cmd + [str(a) for a in args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout, env=_env(tmp),
                       stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def _flat(text):
    return " ".join(str(text).split())


def _tiff(path, extratags=(), seed=1, pages=1):
    rng = np.random.default_rng(seed)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tifffile.TiffWriter(path) as w:
        for i in range(pages):
            img = (rng.random((48, 64, 3)) * 65535).astype(np.uint16)
            w.write(img, photometric="rgb", extratags=list(extratags), metadata=None)
    return path


def _history(path):
    """Every xmpMM:History parameters entry of `path` (ExifTool, UTF-8 argfile)."""
    import tempfile
    fd, argfile = tempfile.mkstemp(suffix=".args")
    os.close(fd)
    Path(argfile).write_text("\n".join(["-charset", "filename=utf8", "-j",
                                        "-XMP-xmpMM:HistoryParameters", str(path)]) + "\n",
                             encoding="utf-8")
    r = subprocess.run(["exiftool", "-@", argfile], capture_output=True)
    os.unlink(argfile)
    v = json.loads(r.stdout.decode("utf-8"))[0].get("HistoryParameters", [])
    return [str(x) for x in (v if isinstance(v, list) else [v])]


_SETTING_LAUNCHER = r'''
import importlib.util, sys
from pathlib import Path
scripts = sys.argv[1]
name, value = sys.argv[2], sys.argv[3] == "True"
sys.path.insert(0, scripts)
spec = importlib.util.spec_from_file_location("jxl_tiff_encoder",
                                              str(Path(scripts) / "jxl_tiff_encoder.py"))
m = importlib.util.module_from_spec(spec)
sys.modules["jxl_tiff_encoder"] = m
spec.loader.exec_module(m)
setattr(m, name, value)
m._RUN_DEFAULTS[name] = value          # main() restores the script's settings from it
sys.argv = ["jxl_tiff_encoder.py"] + sys.argv[4:]
m.main()
'''


# ===================================================================== B1
def test_b1_strip_with_delete_source_is_refused_and_touches_nothing(tmp_path):
    folder = tmp_path / HOSTILE
    tif = _tiff(folder / NAME)
    before = tif.read_bytes()
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", folder, "--mode", "8", "--strip",
                   "--delete-source", "--delete-confirm-off")
    assert rc == 2, out[-3000:]
    flat = _flat(out)
    assert "--strip" in flat and "--delete-source" in flat and "not a copy" in flat, out[-3000:]
    assert tif.read_bytes() == before
    assert not list(folder.glob("*.jxl")), out[-3000:]


@pytest.mark.parametrize("setting,flag", [("STRIP_METADATA", "--delete-source"),
                                          ("DELETE_SOURCE", "--strip")])
def test_b1_the_script_setting_with_the_other_flag_is_refused(tmp_path, setting, flag):
    folder = tmp_path / HOSTILE
    tif = _tiff(folder / NAME)
    launcher = tmp_path / "launch_enc.py"
    launcher.write_text(_SETTING_LAUNCHER, encoding="utf-8")
    rc, out = _run(tmp_path, None, setting, "True", folder, "--mode", "8", flag,
                   "--delete-confirm-off", launcher=launcher)
    assert rc == 2, out[-3000:]
    assert "STRIP_METADATA" in _flat(out), out[-3000:]
    assert tif.exists() and not list(folder.glob("*.jxl"))


def test_b1_s2_the_metadata_gate_keeps_a_tiff_under_strip(monkeypatch, tmp_path):
    """Should anything reach the gate under STRIP_METADATA (main() refuses
    it), the TIFF is kept -- an existing master included (S2) -- and no pixel
    check is started for it."""
    enc = _load("jxl_tiff_encoder")
    monkeypatch.setattr(enc, "STRIP_METADATA", True)
    monkeypatch.setattr(enc, "_metadata_keep_reason", lambda *a, **k: None)
    key = str(tmp_path / NAME)
    skipped = [((key, 0), "skipped", str(tmp_path / "a [1] 50%off.jxl"))]
    why = enc._metadata_gate_why(key, skipped)
    assert why and "--strip" in why
    written = [((key, 0), "ok", key + ".jxl", "the write")]
    assert enc._check_worth_starting(key, written, {}) is False


def _workflow(**adv):
    return {"origin_format": "tiff", "dest_format": "jxl", "input_dir": "x", "mode": 8,
            "workers": 1, "advanced_options": dict(adv)}


def test_b1_the_wizard_refuses_strip_with_delete_originals():
    wiz = _load("jxl_photo")
    problem = wiz._registry_rule_problem(_workflow(strip=True, delete_source=True))
    assert problem and "Strip metadata" in problem and "Delete originals" in problem
    assert wiz._registry_rule_problem(_workflow(strip=True)) is None
    assert wiz._registry_rule_problem(_workflow(delete_source=True)) is None


def test_b1_the_wizard_refuses_the_encoder_s_strip_setting_with_delete(monkeypatch):
    wiz = _load("jxl_photo")
    real = wiz._child_bool_setting
    monkeypatch.setattr(wiz, "_child_bool_setting",
                        lambda m, n, f: True if (m, n) == ("jxl_tiff_encoder",
                                                           "STRIP_METADATA") else real(m, n, f))
    problem = wiz._registry_rule_problem(_workflow(delete_source=True))
    assert problem and "Strip metadata" in problem
    assert wiz._registry_rule_problem(_workflow()) is None


# ===================================================================== m2 / m4
_LAYERS = b"Adobe Photoshop Document Data Block\x008BIMLayr" + bytes(2000)
_DNG = b"Adobe\x00MakN" + bytes(600)


@needs_tools
def test_m2_m4_two_things_not_carried_convert_and_keep_the_tiff(tmp_path):
    folder = tmp_path / HOSTILE
    both = _tiff(folder / NAME, [(37724, 1, len(_LAYERS), _LAYERS, True),
                                 (50740, 1, len(_DNG), _DNG, True)])
    layers = _tiff(folder / "only layers [x].tif", [(37724, 1, len(_LAYERS), _LAYERS, True)],
                   seed=2)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", folder, "--mode", "8", "--effort", "1",
                   "--delete-source", "--delete-confirm-off", "--no-preflight")
    flat = _flat(out)
    assert rc == 0, out[-4000:]
    assert both.exists() and layers.exists(), out[-4000:]
    assert both.with_suffix(".jxl").exists() and layers.with_suffix(".jxl").exists()
    line = next(l for l in out.splitlines() if "Not carried" in l and NAME in l)
    assert "37724" in line and "50740" in line, line
    # m4: the reason of a layers tag lost is the layers', not the tag box's limit
    left = [_flat(l) for l in out.splitlines() if "Metadata left out" in l]
    assert left and not [l for l in left if "over the tag box" in l], left
    assert any("layers" in l for l in left), left


def test_m4_each_not_carried_tag_has_its_own_reason():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_crossfix_r124_metadata_enforced import _GN
    c = _load("jxl_recompressor")._common
    src, out = Path("s.tif"), Path("o.jxl")
    for code, word in ((37724, "layers"), (50740, "DNG"), (34377, "Photoshop")):
        diffs = [(0, "tifftag", code, "lost", "2050 bytes")]
        rep, bad = c._metadata_verdicts(_GN(not_carried=[src], keys=[("tifftag", str(code))]),
                                        "tiff->jxl", diffs, out, src)
        assert rep and not bad, (code, rep, bad)
        assert word in rep[0][4] and "over the tag box" not in rep[0][4], rep
        # the same loss on a TIFF the encoder did not name stays unexpected
        rep, bad = c._metadata_verdicts(_GN(), "tiff->jxl", diffs, out, src)
        assert bad and not rep, (code, rep, bad)
    # the group's rule still says the over-the-limit case
    rep, _bad = c._metadata_verdicts(_GN(not_carried=[src], keys=[("tifftag", "*")]),
                                     "tiff->jxl", [(0, "tifftag", 65010, "lost", "x")],
                                     out, src)
    assert rep and "over the tag box" in rep[0][4]


# ===================================================================== m3
_SWAP_LAUNCHER = r'''
import importlib.util, sys
from pathlib import Path
scripts = sys.argv[1]
sys.path.insert(0, scripts)
spec = importlib.util.spec_from_file_location("jxl_recompressor",
                                              str(Path(scripts) / "jxl_recompressor.py"))
m = importlib.util.module_from_spec(spec)
sys.modules["jxl_recompressor"] = m
spec.loader.exec_module(m)
C = m._common
orig = m._origin_unread_of

def hooked(*a, **k):
    # Step 2 of the group swap, right before its checks of this page: the
    # re-encode's tag box is changed (another program, a failing disk).
    f = sys._getframe(1)
    if f.f_code.co_name == "_swap_group_in_place" and "_new" in f.f_locals:
        new = Path(str(f.f_locals["_new"]))
        out = []
        for b in C._box_list(new.read_bytes()):
            if b[0] == b"uuid" and bytes(b[2][:16]) == C.TAGBOX_UUID:
                recs = [(c, t, r[:-1] + bytes([r[-1] ^ 1]), o)
                        for c, t, r, o in C._tagbox_records(new)]
                box = C._tagbox_bytes(recs)
                b = (b"uuid", box[:8], memoryview(box)[8:])
                print("PLANTED", new.name, flush=True)
            out.append(b)
        C._write_box_parts(new, out)
    return orig(*a, **k)

m._origin_unread_of = hooked
sys.argv = ["jxl_recompressor.py"] + sys.argv[2:]
m.main()
'''


@needs_tools
def test_m3_the_group_swap_reads_the_tag_box_again(tmp_path):
    big = bytes(range(256)) * 24                       # 6 KB: rides in the tag box
    d = tmp_path / HOSTILE
    _tiff(d / "TIFF" / NAME, [(65010, 7, len(big), big, True)], pages=2)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", d / "TIFF", d / "JXL", "--distance", "0",
                   "--effort", "1", "--no-preflight")
    assert rc == 0, out[-3000:]
    pages = sorted((d / "JXL").glob("*.jxl"))
    assert len(pages) == 2, (pages, out[-3000:])
    c = _load("jxl_recompressor")._common
    assert all(c._tagbox_records(p) for p in pages), "no tag box in the masters"
    before = {p: p.read_bytes() for p in pages}
    launcher = tmp_path / "launch_swap.py"
    launcher.write_text(_SWAP_LAUNCHER, encoding="utf-8")
    rc, out = _run(tmp_path, None, d / "JXL", "--mode", "8", "--distance", "0.05",
                   "--effort", "1", "--workers", "1", "--on-downgrade", "convert",
                   "--on-regeneration", "convert", "--on-unknown", "convert",
                   "--no-keep-smaller", "--delete-confirm-off", "--no-preflight",
                   launcher=launcher)
    assert "PLANTED" in out, out[-4000:]
    assert {p: p.read_bytes() for p in pages} == before, out[-4000:]
    assert rc != 0 and "the tag box:" in _flat(out), out[-4000:]


# ===================================================================== distance record
def _fake_version(monkeypatch, mod, version):
    """cjxl's version as `mod`'s common module reads it (None = the probe
    failed): every floor and record of the run follows it."""
    def fake(exe):
        return version
    fake._found = {}
    fake.cache_clear = lambda: None
    monkeypatch.setattr(mod._common, "_tool_version", fake)
    monkeypatch.setattr(mod, "_tool_version", fake, raising=False)


@pytest.mark.parametrize("floor,asked,recorded", [
    (0.05, 0.01, "0.05"), (0.05, 0.03, "0.05"), (0.05, 0.05, "0.05"), (0.05, 1.0, "1.0"),
    (0.05, 0, "0"), (0.01, 0.01, "0.01"), (0.01, 0.03, "0.03"), (0.01, 0.005, "0.01")])
def test_the_recompressor_records_the_distance_cjxl_encodes_at(monkeypatch, floor, asked,
                                                               recorded):
    rec = _load("jxl_recompressor")
    _fake_version(monkeypatch, rec, (0, 13, 0) if floor == 0.05 else (0, 11, 2))
    monkeypatch.setattr(rec, "CJXL_DISTANCE", asked)
    monkeypatch.setattr(rec, "CJXL_EFFORT", 7)
    record = rec._next_record("gen=1 | cjxl d=0.01 e=7", "", "")
    # the older entry is never rewritten; the new one is cjxl's distance
    assert record.endswith(f"cjxl d=0.01 e=7 | cjxl d={recorded} e=7"), record


def test_a_lossless_encode_and_a_text_stay_as_given():
    c = _load("jxl_recompressor")._common
    assert c._effective_distance("cjxl", 0) == 0
    assert c._effective_distance("cjxl", "0.0") == "0.0"
    assert c._effective_distance("cjxl", "x") == "x"


def test_master_max_distance_compares_the_distance_cjxl_encodes_at(monkeypatch):
    """A page this run writes at --distance 0.01 is a d=0.05 master with cjxl
    0.12+ (its record says so): MASTER_MAX_DISTANCE 0.03 keeps its TIFF, as
    it keeps the TIFF of that master on the next run's --delete-skipped."""
    enc = _load("jxl_tiff_encoder")
    _fake_version(monkeypatch, enc, (0, 13, 0))
    monkeypatch.setattr(enc, "MASTER_MAX_DISTANCE", 0.03)
    monkeypatch.setattr(enc, "CJXL_DISTANCE", 0.01)
    monkeypatch.setattr(enc, "DELETE_SKIPPED", False)
    reasons = enc._master_limit_reasons({"x.tif": [(("x.tif", 0), "ok", "x.jxl")]}, {})
    assert "0.05" in reasons.get(os.path.normcase("x.tif"), ""), reasons
    monkeypatch.setattr(enc, "MASTER_MAX_DISTANCE", 0.1)
    assert enc._master_limit_reasons({"x.tif": [(("x.tif", 0), "ok", "x.jxl")]}, {}) == {}


def test_an_old_d001_record_and_a_new_d005_one_are_judged_the_same():
    rec = _load("jxl_recompressor")
    for d_new in (0.05, 0.01, 1.0):
        assert (rec._classify((0.01, 7), d_new, 7, gen=1, floor=0.05)[0]
                == rec._classify((0.05, 7), d_new, 7, gen=1, floor=0.05)[0])


def _floor_text():
    c = _load("jxl_recompressor")._common
    return f"{c._min_effective_distance('cjxl'):g}"


@needs_tools
def test_the_encoder_and_the_recompressor_record_cjxl_s_distance(tmp_path):
    d = tmp_path / HOSTILE
    _tiff(d / "TIFF" / NAME)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", d / "TIFF", d / "JXL", "--distance", "0.01",
                   "--effort", "1", "--no-preflight")
    assert rc == 0, out[-3000:]
    master = d / "JXL" / (Path(NAME).stem + ".jxl")
    floor = _floor_text()
    assert any(h.endswith(f"cjxl d={floor} e=1") for h in _history(master)), _history(master)
    rc, out = _run(tmp_path, "jxl_recompressor.py", d / "JXL", d / "SMALL", "--mode", "0",
                   "--distance", "0.01", "--effort", "1", "--on-downgrade", "convert",
                   "--on-regeneration", "convert", "--on-unknown", "convert",
                   "--no-keep-smaller", "--no-preflight")
    assert rc == 0, out[-3000:]
    small = d / "SMALL" / master.name
    hist = _history(small)
    assert any(f"cjxl d={floor} e=1 | cjxl d={floor} e=1" in h for h in hist), hist


@needs_tools
def test_the_transcoder_records_cjxl_s_distance(tmp_path):
    from PIL import Image
    d = tmp_path / HOSTILE
    d.mkdir(parents=True)
    rng = np.random.default_rng(4)
    Image.fromarray((rng.random((48, 64, 3)) * 255).astype(np.uint8)).save(
        d / "a [1] 50%off.png")
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", d, "--mode", "8", "--force-convert",
                   "--distance", "0.01", "--effort", "1", "--workers", "1")
    assert rc == 0, out[-3000:]
    jxl = d / "a [1] 50%off.jxl"
    assert jxl.exists(), out[-3000:]
    hist = _history(jxl)
    assert any(h.endswith(f"cjxl d={_floor_text()} e=1") for h in hist), hist


# ===================================================================== the advice
@pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS + ("magick",)),
                    reason="needs cjxl, djxl, exiftool and magick on PATH")
def test_a_jpeg_archive_s_derivative_advice_names_jbrd_policy(tmp_path):
    from PIL import Image
    d = tmp_path / HOSTILE
    (d / "JXL").mkdir(parents=True)
    rng = np.random.default_rng(5)
    jpg = tmp_path / "src.jpg"
    Image.fromarray((rng.random((48, 64, 3)) * 255).astype(np.uint8)).save(jpg, quality=90)
    archive = d / "JXL" / "a [1] 50%off.jxl"
    r = subprocess.run(["cjxl", str(jpg), str(archive), "--lossless_jpeg=1"],
                       capture_output=True)
    assert r.returncode == 0 and archive.exists(), r.stderr
    rc, out = _run(tmp_path, "jxl_recompressor.py", d / "JXL", d / "SMALL", "--mode", "0",
                   "--resize-long", "32", "--distance", "1", "--effort", "1",
                   "--no-preflight")
    flat = _flat(out)
    assert "got NO derivative" in flat, out[-3000:]
    i = flat.index("got NO derivative")
    advice = flat[i:i + 600]
    assert "--jbrd-policy convert" in advice and "JPEG archive" in advice, advice
    # what it says writes the derivative
    flags = advice.split("pass ", 1)[1].split(" to write")[0].split()
    rc, out = _run(tmp_path, "jxl_recompressor.py", d / "JXL", d / "SMALL", "--mode", "0",
                   "--resize-long", "32", "--distance", "1", "--effort", "1",
                   "--no-preflight", *flags)
    assert rc == 0 and list((d / "SMALL").glob("*.jxl")), out[-3000:]
    assert "got NO derivative" not in _flat(out)


def test_a_run_that_skipped_every_file_is_no_plain_success():
    wiz = _load("jxl_photo")
    note = wiz._all_skipped_note({"ok": 0, "overwritten": 0, "skipped": 3, "errors": 0})
    assert note and "3" in note and "skipped" in note
    for s in ({"ok": 1, "skipped": 3}, {"ok": 0, "skipped": 0}, {"errors": 1, "skipped": 2},
              {"ok": 0, "skipped": 3, "dry_run": True}, None):
        assert wiz._all_skipped_note(s) is None, s


# ===================================================================== fix pass (round 125's check)
_NUMBER_LAUNCHER = r"""
import importlib.util, json, sys
from pathlib import Path
scripts = sys.argv[1]
settings = json.loads(sys.argv[2])
sys.path.insert(0, scripts)
spec = importlib.util.spec_from_file_location("jxl_tiff_encoder",
                                              str(Path(scripts) / "jxl_tiff_encoder.py"))
m = importlib.util.module_from_spec(spec)
sys.modules["jxl_tiff_encoder"] = m
spec.loader.exec_module(m)
if settings.pop("_unknown_version", False):
    def none(exe):
        return None                      # the probe failed (A-093: a timeout under load)
    none._found = {}
    none.cache_clear = lambda: None
    m._common._tool_version = none
    m._tool_version = none
for k, v in settings.items():
    setattr(m, k, v)
    m._RUN_DEFAULTS[k] = v
sys.argv = ["jxl_tiff_encoder.py"] + sys.argv[3:]
m.main()
"""


def _skipped_reasons(enc, record, limit, monkeypatch):
    """The MASTER_MAX_DISTANCE answer of --delete-skipped for an existing
    master whose encode chain names `record`."""
    monkeypatch.setattr(enc, "MASTER_MAX_DISTANCE", limit)
    monkeypatch.setattr(enc, "DELETE_SKIPPED", True)
    monkeypatch.setattr(enc, "_read_encode_distance_batch",
                        lambda paths: {str(p): record for p in paths})
    key = (os.path.normcase("x.tif"), os.path.normcase("x.jxl"))
    return enc._master_limit_reasons({"x.tif": [(("x.tif", 0), "skipped", "x.jxl")]},
                                     {key: True})


@pytest.mark.parametrize("version", [(0, 13, 0), (0, 11, 2)], ids=["cjxl0.13", "cjxl0.11"])
@pytest.mark.parametrize("limit", [0.03, 0.05, 0.1])
def test_fix_b1_an_old_and_a_new_record_of_one_encode_get_one_answer(monkeypatch, version,
                                                                    limit):
    """A master v2.31.1 wrote at --distance 0.01 records d=0.01; the one this
    version writes from the same TIFF at the same distance records what cjxl
    encoded (d=0.05 from libjxl 0.12, d=0.01 before). MASTER_MAX_DISTANCE
    gives both the same answer, and the same as a page this run writes at
    0.01: kept under 0.03 with cjxl 0.12+ (every lossy distance is 0.05
    there), deleted under 0.05 and 0.1; deleted under all three with 0.11,
    where 0.01 is a real encode."""
    enc = _load("jxl_tiff_encoder")
    _fake_version(monkeypatch, enc, version)
    new_record = float(enc._common._effective_distance("cjxl", 0.01))
    old = bool(_skipped_reasons(enc, 0.01, limit, monkeypatch))
    new = bool(_skipped_reasons(enc, new_record, limit, monkeypatch))
    monkeypatch.setattr(enc, "CJXL_DISTANCE", 0.01)
    monkeypatch.setattr(enc, "DELETE_SKIPPED", False)
    fresh = bool(enc._master_limit_reasons({"x.tif": [(("x.tif", 0), "ok", "x.jxl")]}, {}))
    expected_kept = version >= (0, 12) and limit < 0.05
    assert (old, new, fresh) == (expected_kept,) * 3, (version, limit, old, new, fresh)


@pytest.mark.parametrize("version,limit,floor", [((0, 13, 0), 0.03, "0.05"),
                                                 ((0, 11, 2), 0.005, "0.01")])
def test_fix_b1_a_limit_under_the_floor_gives_advice_that_works(monkeypatch, version, limit,
                                                               floor):
    """Below the cjxl's floor no lossy distance meets the limit: the KEEP line
    says --distance 0 or a higher limit, never "encode at distance 0.03 or
    lower" (the run it says it to WAS at 0.01)."""
    enc = _load("jxl_tiff_encoder")
    _fake_version(monkeypatch, enc, version)
    for reasons in (_skipped_reasons(enc, 0.01 if version < (0, 12) else 0.05, limit,
                                     monkeypatch),
                    _skipped_reasons(enc, 0.2, limit, monkeypatch)):
        text = _flat(" ".join(reasons.values()))
        assert "--distance 0 (lossless)" in text, text
        assert f"raise MASTER_MAX_DISTANCE to {floor}" in text, text
        assert f"at distance {limit:g} or lower" not in text, text
    # a limit at or above the floor keeps the old advice
    text = _flat(" ".join(_skipped_reasons(enc, 0.2, 0.1, monkeypatch).values()))
    assert "at distance 0.1 or lower" in text and "--distance 0 (lossless)" not in text, text


def test_fix_b1_the_start_warning_says_the_same(monkeypatch):
    enc = _load("jxl_tiff_encoder")
    _fake_version(monkeypatch, enc, (0, 13, 0))
    warned = []
    monkeypatch.setattr(enc.logger, "warning", lambda msg, *a, **k: warned.append(str(msg)))
    monkeypatch.setattr(enc, "DELETE_SOURCE", True)
    monkeypatch.setattr(enc, "MASTER_MAX_DISTANCE", 0.03)
    monkeypatch.setattr(enc, "CJXL_DISTANCE", 0.01)
    monkeypatch.setattr(enc, "_would_skip", lambda t, j: False)
    enc._log_master_limit_plan([(Path("x.tif"), Path("x.jxl"))])
    text = _flat(" ".join(warned))
    assert "distance 0.05" in text and "--distance 0 (lossless)" in text, text
    assert "at distance 0.03 or lower" not in text, text


def test_fix_b1_the_wizard_note_judges_by_the_floor(monkeypatch):
    """The note before the HHMM: a run at 0.01 under a 0.03 limit keeps its
    TIFFs with cjxl 0.12+, and the note says so (it said nothing)."""
    wiz = _load("jxl_photo")
    enc = importlib.import_module("jxl_tiff_encoder")
    _fake_version(monkeypatch, enc, (0, 13, 0))
    monkeypatch.setattr(enc, "MASTER_MAX_DISTANCE", 0.03)
    monkeypatch.setattr(enc, "CJXL_DISTANCE", 0.01)
    monkeypatch.setattr(enc, "SCAN_DISTANCE", 0.0)
    note = wiz._master_limit_note({"origin_format": "tiff", "dest_format": "jxl",
                                   "distance": 0.01, "expert_flags": ""})
    assert note and "distance 0.05" in note and "raise MASTER_MAX_DISTANCE to 0.05" in note, note


@pytest.mark.parametrize("version", [None, (0, 11, 2), (0, 13, 0)])
def test_fix_m1_an_unknown_version_records_the_distance_asked(monkeypatch, version):
    """m1: a cjxl whose version probe fails is not taken as 0.12+ for the
    RECORD (a 0.11 run at 0.02 recorded d=0.05); it still is for a judgement
    (a TIFF is never deleted on a guess)."""
    rec = _load("jxl_recompressor")
    c = rec._common
    _fake_version(monkeypatch, rec, version)
    want = {None: (0.02, 0.01), (0, 11, 2): (0.02, 0.01), (0, 13, 0): (0.05, 0.05)}[version]
    assert c._effective_distance("cjxl", 0.02) == want[0]
    assert c._effective_distance("cjxl", 0.005) == (want[1] if version else 0.005)
    assert c._effective_distance("cjxl", 0) == 0
    assert c._min_effective_distance("cjxl") == (0.01 if version == (0, 11, 2) else 0.05)
    monkeypatch.setattr(rec, "CJXL_DISTANCE", 0.02)
    monkeypatch.setattr(rec, "CJXL_EFFORT", 7)
    record = rec._next_record("", "", "")
    assert record.endswith(f"cjxl d={want[0]:g} e=7"), record


@needs_tools
def test_fix_b1_m1_a_real_run_under_a_low_limit(tmp_path):
    """A real encode at --distance 0.01 with MASTER_MAX_DISTANCE 0.03 and a
    delete: with the installed cjxl 0.12+ the TIFF is kept and the advice
    is --distance 0 or a higher limit; with its version probe failing the
    record keeps d=0.01 (the distance asked) and the TIFF is kept all the
    same (judged at the cautious 0.05), the advice saying why."""
    launcher = tmp_path / "launch_num.py"
    launcher.write_text(_NUMBER_LAUNCHER, encoding="utf-8")
    floor = _floor_text()
    for unknown in (False, True):
        d = tmp_path / f"{HOSTILE} {int(unknown)}"
        tif = _tiff(d / NAME)
        settings = {"MASTER_MAX_DISTANCE": 0.03, "_unknown_version": unknown}
        rc, out = _run(tmp_path, None, json.dumps(settings), d, "--mode", "8",
                       "--distance", "0.01", "--effort", "1", "--no-preflight",
                       "--delete-source", "--delete-confirm-off", launcher=launcher)
        assert rc == 0, out[-3000:]
        master = d / (Path(NAME).stem + ".jxl")
        assert master.exists(), out[-3000:]
        hist = _history(master)
        recorded = "0.01" if unknown else floor
        assert any(h.endswith(f"cjxl d={recorded} e=1") for h in hist), hist
        flat = _flat(out)
        if unknown or floor == "0.05":
            assert tif.exists(), out[-3000:]
            assert "--distance 0 (lossless)" in flat, out[-3000:]
            assert "at distance 0.03 or lower" not in flat, out[-3000:]
        if unknown:
            assert "could not be read" in flat, out[-3000:]

#!/usr/bin/env python3
"""R3 of the 2026-11-30 audit fixes (2.31.1-dev6): the identity of the file a
gate judged is kept from the judgement and checked again right before the
unlink / os.replace; the move out of staging; the recompressor's gate.

  A-014  the recompressor's gate checked "source changed?" in pass 1 and
         deleted in pass 3 without asking again: a source rewritten between
         them was deleted. A group's pages are all checked before its first
         unlink.
  A-015  the decoder's gate never checked that the TIFF at the final name is
         still the one this run wrote: a crop saved over it certified the
         deletion of the JXL.
  A-016  the encoder's adopt proved the pair at planning and stamped the
         srcsum of the TIFF as it was AFTER the confirmation.
  A-017  the transcoder judged an existing archive at planning only: a JPEG
         edited during the run was archived over the archive of its previous
         version.
  A-018  the move out of staging replaced a file that appeared at the final
         name during the copy.
  A-019  the volume's serial number said "same volume" for a share of the
         same disk: a copy that damaged bytes went unseen (#749 reopened).
         Since R3 a failed rename means a copy, always compared — also
         without a delete, unless VERIFY_STAGING_COPY is off (the owner's
         decision #12; never off for a run that deletes).
  A-085  in place, group markers that could not be read were read as "no
         group": pages swapped one by one (decision #2: fail closed).
  A-086  --repair-jbrd swapped the file and then could not file its line.
  A-159  (D12) decoder, a TIFF that never left staging keeps the JXLs.
  A-160  (T08) transcoder gate, a source rewritten since it was read is kept.
  A-161  (R01) recompressor gate, group markers unread: nothing deleted.
  #1     the recompressor's VERIFY_ROUNDTRIP is the gate's switch: a run that
         deletes or replaces in place decodes and compares.
  #3     a gate that refuses the whole run is an error (exit 1).
  #16    Ctrl+C: the file in progress finishes its in-place swap (text).

Real codecs and ExifTool, in a folder named with Japanese, [ ], a space and
"100%off %d". Pre-fix proof: the whole base commit extracted beside this file.
"""

import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest
import tifffile

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import jxl_photo_common as common  # noqa: E402
import jxl_jpeg_transcoder as tr  # noqa: E402
import jxl_recompressor as rec  # noqa: E402
import jxl_tiff_decoder as dec  # noqa: E402
import jxl_tiff_encoder as enc  # noqa: E402

real = pytest.mark.skipif(
    any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool")),
    reason="needs cjxl, djxl and exiftool")

HOSTILE = "250118_吾妻山公園_菜の花 [FINAL] 100%off %d"
MODULES = [enc, dec, tr, rec]
IDS = ["encoder", "decoder", "transcoder", "recompressor"]


# ----------------------------------------------------------------- helpers
def _md5(p) -> str:
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


def _env():
    return {**os.environ, "JXLPHOTO_SETTINGS": "", "JXLPHOTO_JXL_THUMB": "0"}


def _script(name, *args):
    r = subprocess.run([sys.executable, str(REPO / name), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=900, env=_env(), stdin=subprocess.DEVNULL)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def _main(mod, monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", [mod.__name__ + ".py", *map(str, args)])
    try:
        mod.main()
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else (1 if e.code else 0)
    return 0


def _page(seed: int, h: int = 120, w: int = 160) -> np.ndarray:
    """A smooth 16-bit page with a little grain: a re-encode of it passes the
    round-trip floors (pure noise does not)."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w]
    base = np.stack([xx * 300 + seed * 900, yy * 380, (xx + yy) * 150], axis=-1)
    return (base + rng.integers(0, 512, base.shape)).clip(0, 65535).astype(np.uint16)


def _tiffs(folder: Path, names, pages: int = 1) -> list:
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for i, name in enumerate(names):
        p = folder / name
        with tifffile.TiffWriter(str(p)) as w:
            for k in range(pages):
                w.write(_page(i * 10 + k), photometric="rgb")
        out.append(p)
    return out


def _masters(root: Path, names, pages: int = 1) -> Path:
    """Lossless masters of smooth TIFFs, written by the encoder."""
    src = root / "TIFF"
    _tiffs(src, names, pages)
    out = root / "JXL"
    rc, log = _script("jxl_tiff_encoder.py", src, out, "--mode", "0", "--distance", "0",
                      "--effort", "1", "--workers", "1")
    assert rc == 0, log[-3000:]
    return out


def _rewrite(p: Path):
    """Other bytes, a new date: a re-export, a second run."""
    p.write_bytes(p.read_bytes() + b"\0" * 16)
    t = time.time() + 5
    os.utime(p, (t, t))


def _jpeg(path: Path, seed: int):
    from PIL import Image
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:96, 0:128]
    arr = np.stack([(xx * 2 + seed * 7) % 256, (yy * 2) % 256, (xx + yy) % 256], axis=-1)
    arr = (arr + rng.integers(0, 8, arr.shape)).clip(0, 255).astype("uint8")
    Image.fromarray(arr).save(path, quality=90)


def _edit_jpeg(p: Path):
    """A COM segment inserted: another JPEG, a new date."""
    data = p.read_bytes()
    com = b"\xff\xfe" + (2 + 9).to_bytes(2, "big") + b"edited!!!"
    p.write_bytes(data[:2] + com + data[2:])
    t = time.time() + 5
    os.utime(p, (t, t))


def _rebuilt_md5(jxl: Path):
    return tr._jxl_reconstruct_md5(jxl)


def _cross_drive(monkeypatch, staged: Path, copy=None):
    """The staging folder on another drive: os.rename of the staged file
    fails as across drives; `copy` (a, b) replaces shutil.copy2."""
    real_rename = os.rename

    def rename(a, b, *x, **k):
        if os.path.normcase(str(a)) == os.path.normcase(str(staged)):
            raise OSError(18, "Invalid cross-device link (simulated)", str(a))
        return real_rename(a, b, *x, **k)

    monkeypatch.setattr(os, "rename", rename)
    if copy is not None:
        monkeypatch.setattr(shutil, "copy2", lambda a, b, *x, **k: copy(a, b))


def _flip_one_byte_copy(a, b):
    data = bytearray(Path(a).read_bytes())
    data[len(data) // 2] ^= 0xFF
    Path(b).write_bytes(bytes(data))
    return b


def _staged(tmp_path: Path, payload: bytes = None) -> Path:
    p = tmp_path / "staging 一時 [s]" / "DSC_0001 (2).out"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(payload if payload is not None else bytes(range(256)) * 64)
    return p


# ======================================================= item 1 — A-014
@real
def test_a014_a_source_rewritten_before_its_delete_is_kept(tmp_path, monkeypatch):
    """Pass 1 judged the first source; while the gate checked the third, the
    first was rewritten. It must stay (its new version was never read)."""
    root = tmp_path / HOSTILE
    masters = _masters(root, ["DSC_0001 (2).tif", "DSC_0002 (2).tif", "DSC_0003 (2).tif"])
    srcs = sorted(masters.glob("*.jxl"))
    assert len(srcs) == 3
    out = root / "small"
    real_flush = rec._flush_to_disk

    def flush(p):
        if Path(p).parent == out and Path(p).name == srcs[2].name:
            _rewrite(srcs[0])
        return real_flush(p)

    monkeypatch.setattr(rec, "_flush_to_disk", flush)
    _main(rec, monkeypatch, masters, out, "--mode", "0", "--distance", "1", "--effort", "1",
          "--workers", "1", "--on-downgrade", "convert", "--on-regeneration", "convert",
          "--on-unknown", "convert", "--delete-source", "--delete-confirm-off")
    assert srcs[0].exists(), "a source rewritten before its delete was deleted"
    assert not srcs[1].exists() and not srcs[2].exists(), "the others are deleted"


@real
def test_a014_a_group_page_rewritten_before_the_deletes_keeps_the_group(tmp_path, monkeypatch):
    root = tmp_path / HOSTILE
    masters = _masters(root, ["scan [3p] (1).tif"], pages=3)
    pages = sorted(masters.glob("*.jxl"))
    assert len(pages) == 3
    out = root / "small"
    real_flush = rec._flush_to_disk

    def flush(p):
        if Path(p).parent == out and Path(p).name == pages[2].name:
            _rewrite(pages[1])
        return real_flush(p)

    monkeypatch.setattr(rec, "_flush_to_disk", flush)
    _main(rec, monkeypatch, masters, out, "--mode", "0", "--distance", "1", "--effort", "1",
          "--workers", "1", "--on-downgrade", "convert", "--on-regeneration", "convert",
          "--on-unknown", "convert", "--delete-source", "--delete-confirm-off")
    assert all(p.exists() for p in pages), "a group was deleted with a page changed"


# ======================================================= item 2 — A-015
@real
@pytest.mark.parametrize("staging", [False, True], ids=["local", "staging"])
def test_a015_a_tiff_saved_over_before_the_gate_keeps_the_jxl(tmp_path, monkeypatch, staging):
    root = tmp_path / HOSTILE
    masters = _masters(root, ["DSC_0001 (2).tif"])
    jxl = next(masters.glob("*.jxl"))
    out = root / "TIFF out"
    real_gate = dec._delete_decoded_sources

    def gate(results, tasks, *a, **k):
        for t in tasks:
            if Path(t["final_tiff"]).exists():           # a crop saved over it
                tifffile.imwrite(str(t["final_tiff"]), _page(99, 40, 40), photometric="rgb")
        return real_gate(results, tasks, *a, **k)

    monkeypatch.setattr(dec, "_delete_decoded_sources", gate)
    extra = ["--staging", str(tmp_path / "staging 一時 [s]")] if staging else []
    _main(dec, monkeypatch, masters, out, "--mode", "0", "--workers", "1", "--no-preview",
          "--delete-source", "--delete-confirm-off", *extra)
    assert jxl.exists(), "the JXL was deleted behind a TIFF this run did not write"


@real
def test_a015_control_the_tiff_this_run_wrote_deletes_the_jxl(tmp_path, monkeypatch):
    root = tmp_path / HOSTILE
    masters = _masters(root, ["DSC_0001 (2).tif"])
    jxl = next(masters.glob("*.jxl"))
    _main(dec, monkeypatch, masters, root / "TIFF out", "--mode", "0", "--workers", "1",
          "--no-preview", "--delete-source", "--delete-confirm-off")
    assert not jxl.exists()


# ======================================================= item 3 — A-016
def _unmarked_archive(root: Path):
    src, out = root / "src", root / "out"
    tif = _tiffs(src, ["DSC_0001 (2).tif"])[0]
    rc, log = _script("jxl_tiff_encoder.py", src, out, "--mode", "2", "--workers", "1",
                      "--distance", "0", "--effort", "1")
    assert rc == 0, log[-3000:]
    for j in out.glob("*.jxl"):
        r = enc._run_exiftool_argfile(["-overwrite_original", "-XMP-dc:Relation=", str(j)],
                                      timeout=120)
        assert r.returncode == 0, r.stderr
        enc.reorder_jxl_boxes(j)
    old = time.time() - 86400
    os.utime(tif, (old, old))
    return src, out, tif


@real
@pytest.mark.parametrize("scan", ["scan", "no-adopt-scan"])
@pytest.mark.parametrize("edited", [True, False], ids=["edited during the question",
                                                       "control"])
def test_a016_a_tiff_edited_after_the_adopt_check_is_not_stamped(tmp_path, monkeypatch,
                                                                  scan, edited):
    src, out, tif = _unmarked_archive(tmp_path / HOSTILE)

    def confirm(_lossy):
        if edited:
            r = enc._run_exiftool_argfile(["-overwrite_original", "-P",
                                           "-Artist=EDITED AFTER THE CHECK", str(tif)],
                                          timeout=120)
            assert r.returncode == 0, r.stderr
        return True

    monkeypatch.setattr(enc, "confirm_deletion_tiff", confirm)
    _main(enc, monkeypatch, src, out, "--mode", "2", "--sync", "--delete-source",
          "--delete-skipped", "--provenance", "adopt", "--workers", "1",
          *(["--no-adopt-scan"] if scan == "no-adopt-scan" else []))
    rel = enc._run_exiftool_argfile(["-s3", "-XMP-dc:Relation", str(out / "DSC_0001 (2).jxl")],
                                    timeout=120).stdout or ""
    if edited:
        assert tif.exists(), "the edited TIFF was deleted: its version was never compared"
        assert "jxlphoto-srcsum" not in rel, "the master was stamped for a TIFF never checked"
    else:
        assert not tif.exists(), "control: an adopted, unchanged TIFF is deleted"
        assert "jxlphoto-srcsum" in rel


# ======================================================= item 4 — A-017
@real
@pytest.mark.parametrize("edited", [True, False], ids=["edited during the run", "control"])
def test_a017_a_jpeg_edited_during_the_run_is_not_archived_over_its_archive(
        tmp_path, monkeypatch, edited):
    d = tmp_path / HOSTILE / "01_Z7"
    names = ["DSC_0001 [x].jpg", "DSC_0002 [x].jpg", "zz_last (2).jpg"]
    for i, n in enumerate(names):
        _jpeg(d / n, i)
    target = d / names[-1]
    original = _md5(target)
    rc, log = _script("jxl_jpeg_transcoder.py", d, "--mode", "0", "--workers", "1")
    assert rc == 0, log[-3000:]
    arch = d / "zz_last (2).jxl"
    assert _rebuilt_md5(arch) == original
    old = time.time() - 3600
    for n in names:
        os.utime(d / n, (old, old))
    real_worker = tr.encode_one_transcode
    state = {"done": False}

    def worker(*a, **k):
        if edited and not state["done"]:
            state["done"] = True
            _edit_jpeg(target)
        return real_worker(*a, **k)

    monkeypatch.setattr(tr, "encode_one_transcode", worker)
    # --delete-source: no pair is set aside as up to date at planning (#542),
    # so the edited JPEG reaches its worker, as in the audit's probe.
    rc = _main(tr, monkeypatch, d, "--mode", "0", "--workers", "1", "--sync",
               "--delete-source", "--delete-confirm-off")
    assert _rebuilt_md5(arch) == original, "the archive of the previous version was replaced"
    if edited:
        assert rc != 0, "a refused file is an error of the run"
        assert target.exists(), "the edited JPEG was never archived: it stays"
    else:
        assert rc == 0


@real
def test_a160_the_transcoder_gate_keeps_a_source_rewritten_since_it_was_read(
        tmp_path, monkeypatch, caplog):
    """T08: _delete_transcoded_sources called with the run's own arguments
    after the source was rewritten (another mtime)."""
    src_dir = tmp_path / HOSTILE / "in"
    _jpeg(src_dir / "DSC_0001 (2).jpg", 1)
    out = tmp_path / HOSTILE / "out"
    seen = {}
    monkeypatch.setattr(tr, "_delete_transcoded_sources", lambda *a: seen.setdefault("args", a))
    _main(tr, monkeypatch, src_dir, out, "--workers", "1", "--force-transcode",
          "--delete-source", "--delete-confirm-off")
    monkeypatch.undo()
    assert "args" in seen, "the gate was never reached: the test proves nothing"
    for key in tr._delete_stats:
        tr._delete_stats[key] = 0
    jpg = src_dir / "DSC_0001 (2).jpg"
    t = jpg.stat().st_mtime + 10
    os.utime(jpg, (t, t))
    tr._delete_transcoded_sources(*seen["args"])
    assert jpg.exists(), "a source rewritten since it was read was deleted"
    assert tr._delete_stats["deleted"] == 0 and tr._delete_stats["kept"] == 1
    assert "source changed since this run read it" in caplog.text


# ======================================================= item 5 — A-018, A-019, #12
def test_a018_a_file_that_appears_during_the_copy_is_never_replaced(tmp_path, monkeypatch):
    staged = _staged(tmp_path)
    final = tmp_path / HOSTILE / "out [A] (2)" / "DSC_0001 (2).out"
    final.parent.mkdir(parents=True)
    key = os.path.normcase(os.path.abspath(str(final)))
    monkeypatch.setitem(enc._planned_outputs, key, None)      # planned: absent

    def copy_then_other_run(a, b):
        shutil.copyfile(a, b)
        final.write_bytes(b"THE OTHER RUN'S ARCHIVE")
        return b

    _cross_drive(monkeypatch, staged, copy_then_other_run)
    assert enc._output_changed_since_planned(final) is None     # before the move
    landed = enc._promote_from_staging(staged, final, enc._output_changed_since_planned)
    assert landed is False
    assert final.read_bytes() == b"THE OTHER RUN'S ARCHIVE", "the other run's file was replaced"
    assert staged.exists(), "the output must stay in staging"
    assert not [p for p in final.parent.iterdir() if p.suffix == ".tmp"], "a temp was left"


@pytest.mark.parametrize("mod", MODULES, ids=IDS)
def test_a018_without_a_checker_a_file_that_appeared_is_not_replaced(mod, tmp_path, monkeypatch):
    staged = _staged(tmp_path)
    final = tmp_path / HOSTILE / "out" / "DSC_0001 (2).out"
    final.parent.mkdir(parents=True)

    def copy_then_other_run(a, b):
        shutil.copyfile(a, b)
        final.write_bytes(b"other")
        return b

    _cross_drive(monkeypatch, staged, copy_then_other_run)
    assert mod._promote_from_staging(staged, final) is False
    assert final.read_bytes() == b"other" and staged.exists()


def test_a018_the_decoder_judges_the_tiff_again_after_the_copy(tmp_path, monkeypatch):
    staged = _staged(tmp_path)
    final = tmp_path / HOSTILE / "TIFF" / "DSC_0001 (2).tif"
    final.parent.mkdir(parents=True)
    final.write_bytes(b"the decode this run judged")
    st = os.stat(final)
    monkeypatch.setitem(dec._judged_outputs, os.path.normcase(str(final)), st)

    def copy_then_edit(a, b):
        shutil.copyfile(a, b)
        final.write_bytes(b"an edit saved meanwhile")
        return b

    _cross_drive(monkeypatch, staged, copy_then_edit)
    assert dec._promote_from_staging(staged, final, dec._judged_change_reason) is False
    assert final.read_bytes() == b"an edit saved meanwhile" and staged.exists()


def test_a018_one_volume_the_rename_is_undone_when_the_name_changed(tmp_path):
    """The rename route: the temp IS the staged file — renamed back."""
    payload = b"staged output"
    staged = _staged(tmp_path, payload)
    final = tmp_path / HOSTILE / "out" / "DSC_0001 (2).out"
    final.parent.mkdir(parents=True)
    final.write_bytes(b"old")
    landed = enc._promote_from_staging(staged, final, lambda p: "simulated: it changed")
    assert landed is False
    assert staged.read_bytes() == payload and final.read_bytes() == b"old"
    assert sorted(p.name for p in final.parent.iterdir()) == [final.name]


@pytest.mark.parametrize("route", ["one volume", "another drive"])
@pytest.mark.parametrize("who", ["planned (encoder)", "judged (decoder)"])
def test_review_an_existing_output_the_run_judged_is_still_replaced(tmp_path, monkeypatch,
                                                                    route, who):
    """The review's control of A-018's rule: --overwrite, or a sync that
    replaces its own older output, moves out of staging OVER the file the lock
    already judged — the no-replace rename is only for a name that was free
    when the move began. Both routes, with each script's real checker."""
    payload = b"the fresh output of this run"
    staged = _staged(tmp_path, payload)
    final = tmp_path / HOSTILE / "out [A] (2)" / "DSC_0001 (2).out"
    final.parent.mkdir(parents=True)
    final.write_bytes(b"the older output this run judged")
    if who.startswith("planned"):
        mod, checker = enc, enc._output_changed_since_planned
        monkeypatch.setattr(enc, "_planned_outputs", {})
        enc._record_planned_outputs([(staged, final)])
        assert enc._planned_outputs, "the planned state was not recorded"
    else:
        mod, checker = dec, dec._judged_change_reason
        monkeypatch.setitem(dec._judged_outputs, os.path.normcase(str(final)), os.stat(final))
    if route == "another drive":
        _cross_drive(monkeypatch, staged)
    assert mod._promote_from_staging(staged, final, checker) is True
    assert final.read_bytes() == payload, "the judged older output was not replaced"
    assert not staged.exists()
    assert sorted(p.name for p in final.parent.iterdir()) == [final.name], "a temp was left"


@pytest.mark.parametrize("mod", MODULES, ids=IDS)
@pytest.mark.parametrize("delete,verify,compared", [
    (False, True, True), (False, False, False), (True, False, True), (True, True, True)],
    ids=["no delete, setting on", "no delete, setting off", "delete, setting off",
         "delete, setting on"])
def test_a019_the_copy_to_another_drive_is_compared(mod, tmp_path, monkeypatch, delete,
                                                   verify, compared):
    """A failed rename = a copy (whatever the volume serial says, A-019); the
    copy is compared — with a delete always (#749), without one unless
    VERIFY_STAGING_COPY is off (the owner's decision #12)."""
    staged = _staged(tmp_path)
    payload = staged.read_bytes()
    final = tmp_path / HOSTILE / "出力 [A] (2)" / "DSC_0001 (2).out"
    final.parent.mkdir(parents=True)
    monkeypatch.setattr(mod, "DELETE_SOURCE", delete)
    monkeypatch.setattr(mod, "VERIFY_STAGING_COPY", verify)
    _cross_drive(monkeypatch, staged, _flip_one_byte_copy)
    landed = mod._promote_from_staging(staged, final)
    if compared:
        assert landed is False, "a damaged copy took the final name"
        assert not final.exists() and staged.read_bytes() == payload
        assert not list(final.parent.iterdir()), "a temp was left"
    else:
        # Not compared: the (damaged) copy lands — what the setting is for.
        assert landed is True and final.exists() and not staged.exists()


def test_a019_the_setting_is_on_and_in_the_overlay_in_every_staging_script():
    for mod in MODULES:
        assert mod.VERIFY_STAGING_COPY is True
        assert mod._OVERLAY_SETTINGS.get("VERIFY_STAGING_COPY") == ("bool",)
        assert "VERIFY_STAGING_COPY" not in mod._OVERLAY_SAFETY_SETTINGS
    assert not hasattr(common, "_same_volume"), "the serial number decides nothing any more"


@real
def test_a159_a_tiff_that_never_left_staging_keeps_the_jxls(tmp_path, monkeypatch):
    """D12: a TIFF already at the final name; the fresh decode's move out of
    staging fails — the old TIFF must not certify the delete."""
    root = tmp_path / HOSTILE
    masters = _masters(root, ["DSC_0001 (2).tif"])
    jxl = next(masters.glob("*.jxl"))
    out = root / "TIFF out"
    rc, log = _script("jxl_tiff_decoder.py", masters, out, "--mode", "0", "--workers", "1",
                      "--no-preview")
    assert rc == 0, log[-3000:]
    monkeypatch.setattr(dec, "_promote_from_staging", lambda *a, **k: False)
    _main(dec, monkeypatch, masters, out, "--mode", "0", "--workers", "1", "--no-preview",
          "--overwrite", "--delete-source", "--delete-confirm-off",
          "--staging", str(tmp_path / "staging 一時 [s]"))
    assert jxl.exists(), "the JXL was deleted on the strength of an older TIFF"


@real
def test_a159_d12_the_gate_keeps_the_jxls_of_a_tiff_that_never_left_staging(
        tmp_path, monkeypatch, caplog):
    """D12 at the gate itself: since #624 a failed move makes the group an
    error before the gate sees it, so the gate's own check ("never left
    staging") is reached only by a group still "ok" whose output is not in
    moved_finals — called here with the run's own arguments and an empty
    moved_finals, over a TIFF that exists (an older decode)."""
    root = tmp_path / HOSTILE
    masters = _masters(root, ["DSC_0001 (2).tif"])
    jxl = next(masters.glob("*.jxl"))
    out = root / "TIFF out"
    seen = {}
    monkeypatch.setattr(dec, "_delete_decoded_sources",
                        lambda *a: seen.setdefault("args", a))
    _main(dec, monkeypatch, masters, out, "--mode", "0", "--workers", "1", "--no-preview",
          "--delete-source", "--delete-confirm-off",
          "--staging", str(tmp_path / "staging 一時 [s]"))
    monkeypatch.undo()
    assert "args" in seen, "the gate was never reached: the test proves nothing"
    results, tasks, _moved, use_staging = seen["args"]
    assert use_staging and all(Path(t["final_tiff"]).exists() for t in tasks)
    for key in dec._delete_stats:
        dec._delete_stats[key] = 0
    dec._delete_decoded_sources(results, tasks, set(), use_staging)
    assert jxl.exists(), "the JXL was deleted on the strength of a TIFF this run never moved"
    assert "KEEP (output never left staging)" in caplog.text


# ======================================================= item 6 — A-086
def _damaged_jbrd(folder: Path) -> Path:
    """A jbrd JXL as v2.0.0-v2.0.3 left it (markers inside, reconstruction
    broken), with a checksums.md5 line naming the ORIGINAL JPEG."""
    from PIL import Image
    folder.mkdir(parents=True, exist_ok=True)
    jpg = folder / "work.jpg"
    arr = (np.random.default_rng(1).random((96, 128, 3)) * 255).astype("uint8")
    Image.fromarray(arr).save(jpg, quality=90)
    r = tr._run_exiftool_argfile(["-q", "-overwrite_original",
                                  "-XMP-dc:Description=caption", "-Make=NIKON", str(jpg)],
                                 timeout=120)
    assert r.returncode == 0, r.stderr
    jxl = folder / "DSC_0001 (2).jxl"
    subprocess.run(["cjxl", str(jpg), str(jxl), "--lossless_jpeg=1"], check=True,
                   capture_output=True)
    r = tr._run_exiftool_argfile(["-q", "-overwrite_original",
                                  "-XMP-dc:Relation+=jxlphoto-src:0123456789abcdef",
                                  "-XMP-dc:Relation+=jxlphoto-srcsum:fedcba9876543210",
                                  str(jxl)], timeout=120)
    assert r.returncode == 0, r.stderr
    assert tr._jxl_reconstruct_md5(jxl) is None, "fixture no longer reproduces the damage"
    (folder / tr.CHECKSUMS_FILENAME).write_text(f"{_md5(jpg)}  {jxl.name}\n", encoding="utf-8")
    jpg.unlink()
    return jxl


@real
def test_a086_a_line_that_cannot_be_filed_leaves_the_file_as_it_was(tmp_path, monkeypatch):
    d = tmp_path / HOSTILE / "archive"
    jxl = _damaged_jbrd(d)
    before = jxl.read_bytes()
    monkeypatch.setattr(tr, "_append_checksum_line", lambda *a, **k: False)
    rc = _main(tr, monkeypatch, d, "--repair-jbrd")
    assert rc != 0, "a repair that could not file its line is not a success"
    assert jxl.read_bytes() == before, "the file was swapped without its line"
    monkeypatch.undo()
    rc2, log2 = _script("jxl_jpeg_transcoder.py", d, "--repair-jbrd")
    assert rc2 == 0 and "REPAIRED" in log2, log2[-3000:]
    rc3, log3 = _script("jxl_jpeg_transcoder.py", d, "--repair-jbrd")
    assert rc3 == 0, log3[-3000:]
    assert tr.read_md5_db(jxl) == tr._jxl_reconstruct_md5(jxl), \
        "the line names the JPEG the repaired file rebuilds"


# ======================================================= item 7 — A-085, A-161
def _three_pages_in_place(tmp_path):
    root = tmp_path / HOSTILE
    masters = _masters(root, ["scan [3p] (1).tif"], pages=3)
    pages = sorted(masters.glob("*.jxl"))
    assert len(pages) == 3
    return masters, pages, {p: _md5(p) for p in pages}


_IN_PLACE = ("--mode", "8", "--distance", "1", "--effort", "1", "--workers", "1",
             "--no-keep-smaller", "--on-downgrade", "convert", "--on-regeneration",
             "convert", "--on-unknown", "convert", "--delete-confirm-off")


@real
def test_a085_unread_group_markers_replace_no_page_in_place(tmp_path, monkeypatch):
    masters, pages, md5s = _three_pages_in_place(tmp_path)
    monkeypatch.setattr(rec, "_read_mpg_markers",
                        lambda paths: ({str(p): None for p in paths}, False))
    rc = _main(rec, monkeypatch, masters, *_IN_PLACE)
    assert {p: _md5(p) for p in pages} == md5s, "a page was replaced without its group"
    assert rc != 0, "pages held for unread markers are errors"


@real
def test_a085_the_second_read_failing_in_process_group_replaces_no_page(tmp_path, monkeypatch):
    masters, pages, md5s = _three_pages_in_place(tmp_path)
    real_read = rec._read_mpg_markers
    calls = {"n": 0}

    def read(paths):
        calls["n"] += 1
        if calls["n"] == 1:
            return real_read(paths)                 # main's hold: read
        return ({str(p): None for p in paths}, False)   # process_group: failed

    monkeypatch.setattr(rec, "_read_mpg_markers", read)
    rc = _main(rec, monkeypatch, masters, *_IN_PLACE)
    assert calls["n"] >= 2
    assert {p: _md5(p) for p in pages} == md5s, "a page was replaced without its group"
    assert rc != 0


@real
def test_a161_r01_unread_group_markers_delete_nothing_and_fail_the_run(tmp_path, monkeypatch,
                                                                       capsys):
    root = tmp_path / HOSTILE
    masters = _masters(root, ["scan [2p] (1).tif"], pages=2)
    pages = sorted(masters.glob("*.jxl"))
    assert len(pages) == 2
    monkeypatch.setattr(rec, "_read_mpg_markers",
                        lambda paths: ({str(p): None for p in paths}, False))
    rc = _main(rec, monkeypatch, masters, root / "small", "--mode", "0", "--distance", "1",
               "--effort", "1", "--workers", "1", "--on-downgrade", "convert",
               "--on-regeneration", "convert", "--on-unknown", "convert",
               "--delete-source", "--delete-confirm-off", "--summary-json")
    assert all(p.exists() for p in pages), "a page was deleted with its group unproven"
    assert rc == 1, "the gate's refusal of the whole run is an error (decision #3)"
    line = next(l for l in capsys.readouterr().out.splitlines()
                if l.startswith(common.SUMMARY_PREFIX))
    assert json.loads(line[len(common.SUMMARY_PREFIX):])["errors"] >= 1


# ======================================================= item 8 — decision #1
def _verified_lines(caplog):
    return [r.getMessage() for r in caplog.records if ">Round-trip verified" in r.getMessage()]


@real
def test_n1_in_place_verifies_each_file_without_the_flag(tmp_path, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    root = tmp_path / HOSTILE
    masters = _masters(root, ["DSC_0001 (2).tif", "DSC_0002 (2).tif"])
    rc = _main(rec, monkeypatch, masters, *_IN_PLACE)
    assert rc == 0
    assert len(_verified_lines(caplog)) == 2, "in place, each re-encode is checked"


@real
def test_n1_a_copy_to_another_folder_without_delete_is_not_verified(tmp_path, monkeypatch,
                                                                     caplog):
    caplog.set_level(logging.DEBUG)
    root = tmp_path / HOSTILE
    masters = _masters(root, ["DSC_0001 (2).tif", "DSC_0002 (2).tif"])
    rc = _main(rec, monkeypatch, masters, root / "small", "--mode", "0", "--distance", "1",
               "--effort", "1", "--workers", "1", "--on-downgrade", "convert",
               "--on-regeneration", "convert", "--on-unknown", "convert")
    assert rc == 0
    assert _verified_lines(caplog) == []


@real
def test_n1_a_re_encode_that_does_not_compare_never_replaces_its_source(tmp_path, monkeypatch):
    root = tmp_path / HOSTILE
    masters = _masters(root, ["DSC_0001 (2).tif"])
    src = next(masters.glob("*.jxl"))
    before = _md5(src)
    monkeypatch.setattr(rec, "_verify_roundtrip_jxl", lambda *a, **k: (False, "simulated"))
    rc = _main(rec, monkeypatch, masters, *_IN_PLACE)
    assert _md5(src) == before, "a re-encode that failed its check replaced the source"
    assert rc != 0


@real
@pytest.mark.parametrize("in_place", [True, False], ids=["in place", "control: a plain copy"])
def test_review_n1_no_djxl_stops_a_run_that_checks_before_any_file(tmp_path, monkeypatch,
                                                                    in_place):
    """Decision #1 turned the check on for a run that never typed
    --verify-roundtrip: without djxl such a run ends with exit 2 before any
    file (every file would fail its check otherwise). A plain copy to another
    folder does not check and runs as before."""
    root = tmp_path / HOSTILE
    masters = _masters(root, ["DSC_0001 (2).tif"])
    src = next(masters.glob("*.jxl"))
    before = _md5(src)
    real_which = shutil.which
    monkeypatch.setattr(shutil, "which",
                        lambda name, *a, **k: None if name == "djxl" else real_which(name, *a, **k))
    if in_place:
        rc = _main(rec, monkeypatch, masters, *_IN_PLACE)
        assert rc == 2, "a run that checks its pixels started without djxl"
        assert _md5(src) == before
        assert sorted(p.name for p in masters.iterdir()) == [src.name], "a file was written"
    else:
        out = root / "small"
        rc = _main(rec, monkeypatch, masters, out, "--mode", "0", "--distance", "1",
                   "--effort", "1", "--workers", "1", "--on-downgrade", "convert",
                   "--on-regeneration", "convert", "--on-unknown", "convert")
        assert rc == 0 and (out / src.name).exists()


def test_n1_the_rule():
    """--verify-roundtrip: every re-encode; the setting: deletes / in place."""
    saved = (rec._VERIFY_TYPED, rec.VERIFY_ROUNDTRIP, rec.DELETE_SOURCE, rec.DERIVATIVE)
    try:
        rec.VERIFY_ROUNDTRIP, rec.DERIVATIVE, rec._VERIFY_TYPED = True, False, False
        rec.DELETE_SOURCE = False
        assert rec._verify_wanted(in_place=True) and not rec._verify_wanted(False)
        rec.DELETE_SOURCE = True
        assert rec._verify_wanted(False)
        rec.VERIFY_ROUNDTRIP, rec.DELETE_SOURCE = False, True
        assert not rec._verify_wanted(True)
        rec._VERIFY_TYPED = True
        assert rec._verify_wanted(False)
        rec.DERIVATIVE = True
        assert not rec._verify_wanted(True), "a derivative is never checked"
    finally:
        rec._VERIFY_TYPED, rec.VERIFY_ROUNDTRIP, rec.DELETE_SOURCE, rec.DERIVATIVE = saved
    assert rec.VERIFY_ROUNDTRIP is True
    assert "VERIFY_ROUNDTRIP" in rec._OVERLAY_SAFETY_SETTINGS


# ======================================================= item 10 — decision #16
def test_n16_the_ctrl_c_line_says_the_in_place_swap_completes():
    import inspect
    text = " ".join(inspect.getsource(common._ctrl_c_finishes_the_run).split())
    text = text.replace('" "', "")         # the message's adjacent literals
    assert "an in-place replacement in progress completes its swap" in text
    assert "no new file starts" in text

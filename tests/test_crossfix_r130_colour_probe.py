"""Round 130 (2.31.3-dev4), #1137: a test of a colour profile that could not run
was taken for "no native form", for every later master of the run."""
import subprocess

import pytest
import tifffile

from _r129_helpers import own
from _r130_helpers import FAST, HOSTILE, load, needs_tools, pixels, run, scene


def profile():
    """Adobe RGB's primaries with a plain gamma: a profile with a native form."""
    return load("jxl_recompressor")._build_matrix_trc_icc(
        "test gamma", [(0.64, 0.33), (0.21, 0.71), (0.15, 0.06)], (0.3127, 0.3290), 563 / 256)


@needs_tools
def test_a_colour_probe_that_could_not_run_is_no_answer(monkeypatch):
    rec = own("jxl_recompressor")
    icc, real, calls = profile(), rec._run_captured, []

    def broken(cmd, *a, **k):
        calls.append(cmd)
        if len(calls) <= broken.first:
            raise OSError(28, "No space left on device")
        return real(cmd, *a, **k)
    broken.first = 1
    monkeypatch.setattr(rec, "_run_captured", broken)
    with pytest.raises(RuntimeError, match="the test of its colour profile could not run"):
        rec._icc_has_native_form(icc, False)
    assert not rec._native_icc_cache
    assert rec._icc_has_native_form(icc, False) is True         # the next file asks again
    assert list(rec._native_icc_cache.values()) == [True]


@needs_tools
@pytest.mark.parametrize("control", [True, False], ids=["the_profile_s_fault", "nothing_works"])
def test_a_profile_the_codec_refuses(monkeypatch, control):
    """No native form only when the same picture goes through without it."""
    rec = own("jxl_recompressor")
    real = rec._run_captured
    state = {"n": 0}

    class Failed:
        returncode, stdout, stderr = 1, b"", b"planted"

    def run_(cmd, *a, **k):
        if "cjxl" in str(cmd[0]):
            state["n"] += 1
            if state["n"] == 1 or not control:
                return Failed()
        return real(cmd, *a, **k)
    monkeypatch.setattr(rec, "_run_captured", run_)
    if control:
        assert rec._icc_has_native_form(profile(), False) is False
        assert list(rec._native_icc_cache.values()) == [False]
    else:
        with pytest.raises(RuntimeError, match="could not run"):
            rec._icc_has_native_form(profile(), False)
        assert not rec._native_icc_cache


@needs_tools
def test_a_failed_probe_costs_one_file_not_the_label_of_the_rest(tmp_path, monkeypatch):
    """Three masters, the first probe fails: one error, two right copies."""
    src, out = tmp_path / HOSTILE / "m", tmp_path / HOSTILE / "small"
    src.mkdir(parents=True)
    for n in range(3):
        tifffile.imwrite(str(src / f"{n}.tif"), pixels(scene(n)), photometric="rgb",
                         metadata=None, software="Capture One",
                         extratags=[(34675, 7, len(profile()), profile(), True)])
    assert run(tmp_path, "jxl_tiff_encoder", src, "--mode", "8", "--distance", "0", *FAST,
               "--delete-source", "--delete-confirm-off")[0] == 0
    monkeypatch.setenv("JXLPHOTO_LOG_DIR", str(tmp_path / "logs"))
    rec = own("jxl_recompressor")
    real, state = rec._tiny_png_with_icc, {"n": 0}

    def once(*a, **k):
        state["n"] += 1
        if state["n"] == 1:
            raise OSError(28, "No space left on device")
        return real(*a, **k)
    monkeypatch.setattr(rec, "_tiny_png_with_icc", once)
    monkeypatch.setattr("sys.argv", ["jxl_recompressor.py", str(src), str(out), "--mode", "2",
                                     "--distance", "1", "--effort", "1", "--workers", "1",
                                     "--no-preflight"])
    with pytest.raises(SystemExit) as e:
        rec.main()
    done = sorted(out.glob("*.jxl"))
    assert e.value.code == 1 and len(done) == 2, done
    for j in done:                                  # its own colours, not "sRGB"
        said = subprocess.run(["jxlinfo", str(j)], capture_output=True, text=True).stdout
        assert "Color space: RGB" in said and "sRGB" not in said, said

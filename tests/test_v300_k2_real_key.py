#!/usr/bin/env python3
"""3.0.0-dev2 (the check of K2, minor 2): `_real_key` gives one folder one key,
however it is written: a junction, `\\\\?\\`, a share of this computer. With two
keys for one folder "the output is the input" was not seen, and a run read its
own outputs.

The share is this computer's own administrative one of the test's drive; where it
does not answer, those cases are skipped.
"""
import os
import subprocess

import pytest

from _r128_helpers import HOSTILE, load, needs_tools, run
from _r130_helpers import FAST, write_tiff

com = load("jxl_photo_common")
pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows' spellings")


def spelled(how, p):
    p = str(p)
    drive, rest = os.path.splitdrive(p)
    if "share" in how:
        host = os.environ["COMPUTERNAME"] if "name" in how else "localhost"
        unc = rf"\\{host}\{drive[0]}$"
        if not os.path.isdir(unc + os.path.dirname(rest)):
            pytest.skip("no administrative share here")
        return (r"\\?\UNC" + unc[1:] if "prefix" in how else unc) + rest
    return {"prefix": "\\\\?\\" + p, "slashes": p.replace("\\", "/"), "case": p.swapcase(),
            "dots": os.path.join(p, "x", ".."), "plain": p, "end": p + "\\"}[how]


HOWS = ["plain", "end", "slashes", "case", "dots", "prefix", "share", "share by name", "share, prefix"]


@pytest.fixture
def lib(tmp_path):
    d = tmp_path / HOSTILE
    d.mkdir()
    return d


@pytest.mark.parametrize("how", HOWS)
def test_one_folder_has_one_key(lib, how):
    (lib / "real" / "sub").mkdir(parents=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(lib / "link"), str(lib / "real")], check=True,
                   capture_output=True)
    key = com._real_key(lib / "real")
    assert key == os.path.normcase(str(lib / "real"))
    for p in (lib / "real", lib / "link"):
        assert com._real_key(spelled(how, p)) == key
        assert com._real_key(spelled(how, p / "sub" / "not there yet")) == \
            os.path.join(key, "sub", "not there yet")
        assert com._real_key(spelled(how, p.parent / "real2")) != key
    os.rmdir(lib / "link")


def test_in_folder():
    a = com._in_folder
    assert a("e:\\x", "e:\\x") and a("e:\\x\\y", "e:\\x") and a("e:\\x", "e:\\")
    assert not a("e:\\x2", "e:\\x") and not a("e:\\", "e:\\x")


def test_a_named_share(lib, monkeypatch):
    """Its folder stands in the registry; here a name for the test's folder. The
    same name on another computer, with another folder behind it, stays a share."""
    unc = spelled("share", lib)
    (lib / "in").mkdir()
    (lib.parent / "other" / "in").mkdir(parents=True)
    stat, realpath = os.stat, os.path.realpath
    shown = {}

    def through(f):
        def call(p, *a, **k):
            s = str(p)
            return f(shown["to"] + s[len(r"\\nas\Fotos"):] if s.startswith(r"\\nas\Fotos") else p, *a, **k)
        return call
    monkeypatch.setattr(com.os, "stat", through(stat))
    monkeypatch.setattr(com.os.path, "realpath",
                        lambda p, *a, **k: str(p) if str(p).startswith(r"\\nas") else realpath(p, *a, **k))
    monkeypatch.setattr(com, "_shared_folder", lambda name: str(lib) if name == "Fotos" else None)
    shown["to"] = unc
    assert com._real_key(r"\\nas\Fotos\in\new") == os.path.normcase(str(lib / "in" / "new"))
    shown["to"] = str(lib.parent / "other")
    assert com._real_key(r"\\nas\Fotos\in\new") == r"\\nas\fotos\in\new"
    assert com._real_key(r"\\nas\Else\in") == r"\\nas\else\in"


def test_the_shares_of_the_registry():
    assert com._shared_folder("e$") == "e:\\" and com._shared_folder("ADMIN$x") is None


@needs_tools
@pytest.mark.parametrize("how", ["prefix", "share"])
def test_keep_folders_sees_its_own_folders(tmp_path, lib, how):
    src = lib / "in"
    write_tiff(src / "A" / "a.tif", 1)
    for out in (src, src.parent):
        rc, said = run(tmp_path, "jxl_tiff_encoder", src, spelled(how, out), "--mode", "2",
                       "--keep-folders", *FAST)
        assert rc == 2 and "nor one above it" in " ".join(said.split()), said[-1500:]
    assert not list(lib.rglob("*.jxl"))

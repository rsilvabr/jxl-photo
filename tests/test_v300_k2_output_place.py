#!/usr/bin/env python3
"""3.0.0-dev2 (the re-check of K2): where the output folder of a --keep-folders
run may lie. Never in the input, by its name, by its real place, or by a junction
through which the search comes to it: a file there was written over, or read as a
photo of the library. Beside the input the option has mode 2's own rules for a
file that is there already.
"""
import json
import os
import subprocess
import sys

import pytest

from _r128_helpers import HOSTILE, SCRIPTS, env, load, needs_tools, run, summary
from _r130_helpers import FAST, holds, set_date
from test_v300_k1_rows import Kit, preset, write_csv
from test_v300_k2_keep_folders import KEEP, ROUTES, lib, made, masters  # noqa: F401

FOUR = ["tiff to jxl", "jxl to tiff", "jxl to jxl", "jpeg to jxl"]
PHOTOS = {"DSC_1": 1, "A/DSC_1": 2}
windows = pytest.mark.skipif(os.name != "nt", reason="junctions and shares are Windows'")


def link(at, to):
    to.mkdir(parents=True, exist_ok=True)
    at.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(at), str(to)], check=True, capture_output=True)


def share(p):
    return rf"\\localhost\{p.drive[0]}$" + str(p)[2:]


# name -> (the output folder of the input folder `s`, after what is made; refused?)
PLACES = {
    "the input": (lambda s: s, True),
    "inside": (lambda s: s / "A" / "Best", True),
    "inside, there": (lambda s: (s / "Best").mkdir() or s / "Best", True),
    "inside, another case": (lambda s: str(s).upper() + "/Best", os.name == "nt"),
    "above": (lambda s: s.parent, True),
    "beside": (lambda s: s.parent / "out", False),
    "beside, begins alike": (lambda s: s.parent / f"{s.name} 2", False),
    "beside, there": (lambda s: (s.parent / "out").mkdir() or s.parent / "out", False),
    "inside, by \\\\?\\": (lambda s: f"\\\\?\\{s}\\Best", True),
    "beside, by \\\\?\\": (lambda s: f"\\\\?\\{s.parent}\\out", False),
    "inside, by a share": (lambda s: share(s / "Best"), True),
    "beside, by a share": (lambda s: share(s.parent / "out"), False),
    "a junction in the input, by it": (
        lambda s: link(s / "Link", s.parent / "x") or s / "Link" / "Best", True),
    "a junction in the input, by its target": (
        lambda s: link(s / "A" / "Link", s.parent / "x") or s.parent / "x" / "Best", True),
    "a junction in the input to the output": (
        lambda s: link(s / "Link", s.parent / "x" / "Best") or s.parent / "x" / "Best", True),
    "a junction in the input to below the output": (
        lambda s: link(s / "Link", s.parent / "x" / "Best" / "A") or s.parent / "x" / "Best", True),
    "a junction behind a junction": (
        lambda s: link(s / "Link", s.parent / "x") or link(s.parent / "x" / "L", s.parent / "y")
        or s.parent / "y" / "Best", True),
    "a junction elsewhere that leads into the input": (
        lambda s: link(s.parent / "J", s / "A") or s.parent / "J" / "Best", True),
    "a junction in the output, back to another folder of the input": (
        lambda s: link(s.parent / "out" / "A", s / "B") or s.parent / "out", True),
    "a junction in the output, back to the same folder": (
        lambda s: link(s.parent / "out" / "A", s / "A") or s.parent / "out", True),
    "a junction deep in the output, to above the input": (
        lambda s: link(s.parent / "out" / "A" / "C", s.parent) or s.parent / "out", True),
    "a junction in the output to somewhere else": (
        lambda s: link(s.parent / "out" / "Z", s.parent / "x") or s.parent / "out", False),
    "a junction in the input to somewhere else": (
        lambda s: link(s / "Link", s.parent / "x") or s.parent / "out", False),
    "a junction in the input to its own top": (
        lambda s: link(s / "Loop", s.parent / "empty") or s.parent / "out", False),
}
NEEDS_NT = [p for p in PLACES if "junction" in p or "by" in p]


@needs_tools
@pytest.mark.parametrize("place", [pytest.param(p, marks=windows if p in NEEDS_NT else (),
                                                id=p.replace("\\", "")) for p in PLACES])
@pytest.mark.parametrize("route", FOUR)
def test_where_the_output_folder_lies(tmp_path, lib, route, place):  # noqa: F811
    script, opts, kind, ending = ROUTES[route]
    src = lib(kind, places=PHOTOS)
    where, refused = PLACES[place]
    out = where(src)
    before = sorted(map(str, src.parent.rglob("*")))
    for more in (["--dry-run"], []):
        rc, said = run(tmp_path, script, src, out, *KEEP, *opts, "--sync", *more, "--summary-json")
        if refused:
            assert rc == 2 and "--keep-folders needs an output folder" in " ".join(said.split()), said
            assert sorted(map(str, src.parent.rglob("*"))) == before
        else:
            assert rc == 0 and summary(said)["ok"] == 2, said[-2500:]
    if refused and place not in ("the input", "above"):
        assert "choose one beside it" in " ".join(said.split())
    if not refused:
        assert made(src.parent / os.path.basename(str(out)), ending) == PHOTOS


@needs_tools
def test_a_single_file_has_no_folder_of_its_own(tmp_path, lib):  # noqa: F811
    for route in FOUR:
        script, opts, kind, ending = ROUTES[route]
        f = lib(kind, places=PHOTOS) / "A" / f"DSC_1.{kind}"
        rc, said = run(tmp_path, script, f, f.parent / route, *KEEP, *opts)
        assert rc == 0 and made(f.parent / route, ending) == {"DSC_1": 2}, said[-2000:]


@needs_tools
@pytest.mark.parametrize("flag", ["--sync", "--overwrite"])
@pytest.mark.parametrize("who", ["another program's", "another photo of ours", "ours"])
@pytest.mark.parametrize("route", FOUR)
def test_a_file_that_is_there_has_mode_2s_own_rules(tmp_path, lib, route, who, flag):  # noqa: F811
    script, opts, kind, ending = ROUTES[route]
    src, got = lib(kind, places={"DSC_1": 1}), []
    for more in (("--mode", "2"), KEEP):
        out = tmp_path / HOSTILE / f"out {len(got)}"
        if who == "another program's":
            lib(ending[1:], out, {"DSC_1": 2})
        else:
            other = src if who == "ours" else lib(kind, tmp_path / HOSTILE / "else", {"DSC_1": 2})
            rc, said = run(tmp_path, script, other, out, "--mode", "2", *opts)
            assert rc == 0, said[-2000:]
        there = out / f"DSC_1{ending}"
        set_date(there, 1.6e9)
        rc, _said = run(tmp_path, script, src, out, *more, *opts, flag)
        got.append((rc, holds(there), there.stat().st_mtime == 1.6e9))
    assert got[0] == got[1]


@windows
def test_an_entry_nobody_can_follow_hides_no_other(tmp_path):
    com = load("jxl_photo_common")
    src = tmp_path / "in"
    src.mkdir()
    link(src / "a", tmp_path / "gone")
    (tmp_path / "gone").rmdir()
    link(src / "b", tmp_path / "loop")
    link(tmp_path / "loop" / "up", tmp_path / "loop")
    assert com._keep_folders_problem(2, src, tmp_path / "x" / "out", False) is None
    link(src / "c", tmp_path / "x")
    assert str(src / "c") in com._keep_folders_problem(2, src, tmp_path / "x" / "out", False)
    # a whole drive as the input: nothing lies beside it
    root = src.anchor
    assert com._keep_folders_problem(2, root, src, False).endswith("choose one beside it")


# ---- a list, a preset, a serve process -----------------------------------------

@pytest.fixture
def kit(tmp_path, monkeypatch, capsys):
    k = Kit(tmp_path, monkeypatch, capsys)
    k.src = tmp_path / HOSTILE / "in"
    for f in (k.src / "a.jxl", k.src / "Best" / "a.jxl", k.src.parent / "first" / "b.jxl"):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x")
    return k


BY = ["its own option", "typed as an expert flag"]


@pytest.mark.parametrize("dry", [[], ["--dry-run"]], ids=["run", "dry"])
@pytest.mark.parametrize("how", ["inside", pytest.param("a junction", marks=windows)])
@pytest.mark.parametrize("job", ["a list", *BY])
def test_refused_before_anything_starts(kit, job, how, dry):
    out = kit.src / "Best"
    if how == "a junction":
        link(kit.src / "Link", kit.src.parent / "x")
        out = kit.src.parent / "x" / "Best"
    jxl = dict(origin="jxl", kind="jxl_recompress")
    if job == "a list":
        first = kit.src.parent / "first"
        csv = write_csv(kit.src.parent / "l.csv", "Source,Destination,Mode,Direction,KeepFolders", [
            f'"{first}","{first}-out",2,jxl2jxl,yes', f'"{kit.src}","{out}",2,jxl2jxl,yes'])
        kit.presets(P=preset(csv, **jxl))
    else:
        typed = job == BY[1]
        kit.presets(P=preset(folder=kit.src, mode=2, **jxl,
                             last_expert_flags="--keep-folders" if typed else None,
                             last_mode_config={"output_dir": str(out), "keep_folders": not typed}))
    code, said = kit.run("--run-preset", "P", *dry)
    said = " ".join(said.split())
    assert code == 2 and not kit.calls, said[-2000:]
    assert "needs an output folder outside the input folder" in said and "Nothing was started" in said
    assert ("manifest row 2" in said) is (job == "a list")


def test_a_serve_process_refuses_that_job_and_goes_on(tmp_path, lib):  # noqa: F811
    src = lib("tif", places=PHOTOS)
    outs = [src / "Best", src.parent / "out"]
    for o in outs:
        o.mkdir()
    jobs = "".join(json.dumps({"id": str(n), "input": str(src), "output": str(o)}) + "\n"
                   for n, o in enumerate(outs))
    r = subprocess.run([sys.executable, str(SCRIPTS / "jxl_tiff_encoder.py"), "--serve", *KEEP, *FAST],
                       input=jobs, capture_output=True, text=True, encoding="utf-8", env=env(tmp_path))
    said = [json.loads(line) for line in r.stdout.splitlines()]
    assert [a["exit"] for a in said if "exit" in a] == [2, 0], r.stdout
    assert "outside the input folder" in r.stdout
    assert not list(outs[0].iterdir()) and made(outs[1], ".jxl") == PHOTOS

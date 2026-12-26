"""3.0.0-dev3 (K3): the checks of a folder list know one folder written in two
ways -- the long-path prefix, a junction, a share of a local folder, a dot at the
end -- as they knew two rows on one file. Before, the order of the rows decided
which of two photos kept the name."""
import os
import subprocess
from pathlib import Path

import pytest

import jxl_photo as wp

windows = pytest.mark.skipif(os.name != "nt", reason="spellings of Windows")
WAYS = ["prefix", "junction", "dot", "share", "letters", "slash"]


@pytest.fixture
def lib(tmp_path):
    for d in ("A", "B", "S/in", "out"):
        (tmp_path / d).mkdir(parents=True)
    for d in ("A", "B", "S", "S/in"):
        (tmp_path / d / "a.tif").write_bytes(b"x")
    wp._place.cache_clear()
    return tmp_path


def _way(path, how):
    path = Path(path)
    if how == "prefix":
        return "\\\\?\\" + str(path)
    if how == "dot":
        return str(path) + "."
    if how == "letters":
        return str(path).upper()
    if how == "slash":
        return str(path).replace("\\", "/") + "/"
    if how == "junction":
        j = path.parent / f"way to {path.name}"
        if not j.exists():
            subprocess.run(["cmd", "/c", "mklink", "/J", str(j), str(path)], check=True,
                           capture_output=True)
        return str(j)
    drive, rest = os.path.splitdrive(str(path))
    share = f"\\\\localhost\\{drive[0]}$" + rest
    if not os.path.isdir(share):
        pytest.skip("no administrative share here")
    return share


def _menu():
    return wp.InteractiveMenu.__new__(wp.InteractiveMenu)


def _collisions(rows):
    m = _menu()
    m.build_child_cmd = lambda script, o, d, src, out, mode, *a, **k: [
        "python", script, src, out, "--mode", str(mode)]
    needs = m._manifest_needs_collision_scan(rows, "_EXPORT")
    sink = {}
    found = m._manifest_output_collisions(rows, {".tif", ".tiff"}, origin="tiff", dest="jxl",
                                          cross_sink=sink)
    return needs, found, sink


@windows
@pytest.mark.parametrize("how", WAYS)
def test_two_rows_that_write_into_one_folder(lib, how):
    out = lib / "out"
    needs, found, _ = _collisions([(str(lib / "A"), str(out), 2), (str(lib / "B"), _way(out, how), 2)])
    assert needs and len(found) == 1


@windows
@pytest.mark.parametrize("how", WAYS)
def test_an_output_folder_that_does_not_exist_yet(lib, how):
    if how == "junction":
        first, second = str(lib / "out" / "new"), str(Path(_way(lib / "out", how)) / "new")
    else:
        first, second = str(lib / "new"), _way(lib / "new", how) if how != "share" else str(
            Path(_way(lib, how)) / "new")
    needs, found, _ = _collisions([(str(lib / "A"), first, 2), (str(lib / "B"), second, 2)])
    assert needs and len(found) == 1


@windows
@pytest.mark.parametrize("how", WAYS)
def test_one_source_twice_and_one_inside_the_other(lib, how):
    s = str(lib / "S")
    over = wp.InteractiveMenu._manifest_source_overlaps
    assert len(over([(s, "", 3), (_way(s, how), "", 3)])) == 1
    inner = _way(lib / "S" / "in", how)
    assert len(over([(s, "", 3), (inner, "", 3)])) == 1
    assert len(over([(inner, "", 3), (s, "", 3)])) == 1
    # A flat mode never reads the folder below it, as before.
    assert not over([(s, "", 1), (inner, "", 3)])


@windows
@pytest.mark.parametrize("how", ["prefix", "junction", "share"])
def test_the_scan_is_not_skipped_and_an_output_that_is_a_source(lib, how):
    m = _menu()
    a, b = str(lib / "S"), _way(lib / "S", how)
    assert m._manifest_needs_collision_scan([(a, a, 3), (b, b, 3)], "_EXPORT")
    rows = [(str(lib / "A"), str(lib / "out"), 2), (_way(lib / "out", how), "x", 0)]
    _n, _f, sink = _collisions(rows[:1])
    assert len(wp.InteractiveMenu._manifest_output_source_collisions(rows, sink)) == 1


def test_places_that_only_look_alike_stay_apart(lib):
    """Two folders of one name, one beside the other with a longer name, one
    that is missing: no refusal that was not there before."""
    for d in ("x/lib", "y/lib", "lib2"):
        (lib / d).mkdir(parents=True)
        (lib / d / "a.tif").write_bytes(b"x")
    rows = [(str(lib / d), str(lib / d), 3) for d in ("x/lib", "y/lib", "lib2", "missing", "S")]
    assert not wp.InteractiveMenu._manifest_source_overlaps(rows)
    assert not _menu()._manifest_needs_collision_scan(rows, "_EXPORT")
    assert not wp._same_place(lib / "x" / "lib", lib / "y" / "lib")
    assert not wp._place_below(lib / "lib2", lib / "S")
    assert not wp._same_place(lib / "none a", lib / "none b")
    needs, found, _ = _collisions([(str(lib / "A"), str(lib / "o1"), 2),
                                   (str(lib / "B"), str(lib / "o2"), 2)])
    assert needs and not found


@pytest.mark.skipif(not hasattr(os, "link"), reason="no hard links")
def test_two_names_of_one_file_are_still_two_files(lib):
    """As before: a hard link with another folder is no 'same row twice'."""
    os.unlink(lib / "B" / "a.tif")
    os.link(lib / "A" / "a.tif", lib / "B" / "a.tif")
    _n, found, _ = _collisions([(str(lib / "A"), str(lib / "out"), 2),
                                (str(lib / "B"), str(lib / "out"), 2)])
    assert len(found) == 1

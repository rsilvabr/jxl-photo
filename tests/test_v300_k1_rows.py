#!/usr/bin/env python3
"""3.0.0-dev1 (K1): `--rows FILE` beside --run-preset, and the totals of a preset
of one folder.

--rows runs some rows of a folder list, in a chosen order. Its whole safety is
that EVERY row is read and checked first: with two rows on one file and one of
them off, the other would write over the first one's master. So the refusals
here are asked with one row off. The first half runs the wizard in this process
with a child that only notes its command line; the second half runs the real
thing, in a folder with Japanese, brackets, a space and a %.

Another checkout can be tested: JXLPHOTO_SCRIPTS_UNDER_TEST.
"""
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

from _r128_helpers import HOSTILE, SCRIPTS, env, load, needs_tools
from _r130_helpers import write_tiff

HEAD7 = "Source,Destination,Mode,Direction,ExportSubfolder,ExportJxlFolder"
YEARS = ("2024", "2025", "2026")


def preset(csv=None, folder=None, mode=99, dest="jxl", origin="tiff", kind="jxl_tiff_encoder", **more):
    p = {"last_input_dir": str(folder or csv.parent), "last_output_mode": str(mode),
         "last_manifest_path": str(csv) if csv else None, "last_origin_format": origin,
         "last_dest_format": dest, "last_conversion_type": kind, "last_workers": 2,
         "last_effort": 1, "last_distance": 0.1, "last_mode_config": {},
         "last_advanced_options": {"overwrite": False, "sync": True}}
    p.update(more)
    return p


def write_csv(path, head, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join([head, *rows]) + "\n", encoding="utf-8-sig")
    return path


def list_of(w, csv, origin, dest="jxl"):
    """The rows of a list as a program gets them: from the wizard's own reader."""
    class Reader(w.InteractiveMenu):
        def __init__(self):
            pass
    opts = []
    rows = Reader()._load_manifest_entries(str(csv), origin, dest, row_options=opts)
    return [[*r, o] for r, o in zip(rows, opts)]


# ---- in this process --------------------------------------------------------

class Kit:
    """The wizard's own command line, its config a file of this test, and a
    child that notes its command and answers `rc`."""

    def __init__(self, tmp, monkeypatch, capsys):
        self.w = load("jxl_photo")
        self.tmp, self.capsys, self.calls, self.rc = tmp, capsys, [], {}
        self.config = tmp / "config.json"
        self.mp = monkeypatch
        kit = self

        def child(menu, cmd, idle_timeout=None):
            kit.calls.append([str(c) for c in cmd])
            rc = kit.rc.get(len(kit.calls), 0)
            menu._last_child_usage_error = None
            # Ctrl+C, and the code the child then ended with ("stop 2": 2)
            stop = {"stop": 130, "stop 2": 2, "stop killed": None}
            menu._last_child_rc = stop.get(rc, rc)
            menu._last_child_summary = menu._parse_child_summary(
                "##JXLSUM## " + json.dumps({"ok": 3, "overwritten": 1, "skipped": 2,
                                            "errors": int(rc == 1), "dry_run": "--dry-run" in cmd,
                                            "log": f"child{len(kit.calls)}.log"}))
            if rc in stop:
                raise KeyboardInterrupt
            return rc
        monkeypatch.setattr(self.w.ConfigManager, "_get_config_path", lambda s: self.config)
        monkeypatch.setattr(self.w.DependencyChecker, "check_dependencies",
                            lambda *a, **k: {"cjxl": True, "djxl": True})
        monkeypatch.setattr(self.w.InteractiveMenu, "_stream_child", child)
        monkeypatch.setattr(self.w, "WRAPPER_LOG_DIR", tmp / "wizard_logs")

    def presets(self, **named):
        self.config.write_text(json.dumps({"presets": named}), encoding="utf-8")

    def list_of(self, csv, origin="tiff", dest="jxl"):
        """The rows as a program gets them: from the wizard's own reader."""
        return list_of(self.w, csv, origin, dest)

    def rows(self, csv, run, name="P", **change):
        d = {"schema": 1, "preset": name, "list": self.list_of(csv), "run": run, **change}
        f = self.tmp / "rows [1] 行.json"
        f.write_text(json.dumps({k: v for k, v in d.items() if v is not Ellipsis}),
                     encoding="utf-8")
        return f

    def run(self, *args):
        """(exit code, output); .calls holds the children started."""
        self.calls.clear()
        self.capsys.readouterr()
        self.mp.setattr(sys, "argv", ["jxl_photo.py", *[str(a) for a in args]])
        with pytest.raises(SystemExit) as e:
            self.w.main()
        got = self.capsys.readouterr()
        return e.value.code, got.out + got.err

    def sources(self):
        return [c[2] for c in self.calls]

    def log(self):
        return max((self.tmp / "wizard_logs").glob("*.log"),
                   key=lambda f: f.stat().st_mtime_ns).read_text(encoding="utf-8")


@pytest.fixture
def kit(tmp_path, monkeypatch, capsys):
    return Kit(tmp_path, monkeypatch, capsys)


@pytest.fixture
def years(kit):
    """A list of four rows, mode 7; row n is self.src[n]."""
    lib = kit.tmp / HOSTILE
    kit.src = {n: lib / y for n, y in enumerate(("2024", "2025", "2026", "2027"), 1)}
    for d in kit.src.values():
        (d / "_EXPORT" / "TIFF16").mkdir(parents=True)
    kit.csv = write_csv(lib / "list.csv", HEAD7,
                        [f'"{d}",,7,tiff2jxl,TIFF16,16B_JXL' for d in kit.src.values()])
    kit.presets(P=preset(kit.csv), Q=preset(kit.csv))
    return kit


def refused(kit, code, out):
    """Exit 2, no child, no log of a run."""
    assert code == 2, (code, out[-1500:])
    assert not kit.calls and not (kit.tmp / "wizard_logs").exists(), out[-1500:]
    return " ".join(out.split())


def test_the_chosen_rows_in_the_chosen_order_under_their_own_numbers(years):
    code, out = years.run("--run-preset", "P", "--rows", years.rows(years.csv, [3, 1]))
    assert code == 0, out
    assert years.sources() == [str(years.src[3]), str(years.src[1])]
    heads = [ln for ln in out.splitlines() if re.match(r"^\[\d+/\d+\]", ln)]
    assert [h.split(" | ")[0] for h in heads] == ["[1/2] row 3", "[2/2] row 1"], heads
    log = years.log()
    # the table, the full paths and the rows that were off: numbers of the whole list
    assert re.findall(r"^  (\d+) +7 ", log, re.M) == ["3", "1"], log
    assert f"  [3] mode 7 | ok | {years.src[3]}\n  [1] mode 7 | ok | {years.src[1]}\n" in log
    assert f"  [2] off | mode 7 | {years.src[2]}\n  [4] off | mode 7 | {years.src[4]}\n" in log
    assert "Rows of the list: 2 of 4 chosen, 2 off" in log and "Rows of the list: 2 of 4" in out
    assert re.search(r"^  TOTAL files +6 +2 +4 +0 +0$", log, re.M), log


def test_the_rest_of_a_stopped_run_keeps_its_numbers(years):
    f = years.rows(years.csv, [4, 2, 1])
    for rc, exit_code, state in (("stop", 130, "interrupted"), (-1, 1, "killed")):
        years.rc = {2: rc}
        code, out = years.run("--run-preset", "P", "--rows", f)
        assert code == exit_code and years.sources() == [str(years.src[4]), str(years.src[2])]
        log = years.log()
        assert re.findall(r"^  \[(\d)\] mode 7 \| ([a-z ]+) \|", log, re.M) == \
            [("4", "ok"), ("2", state), ("1", "not started")], log


def test_a_missing_source_and_a_failure_keep_their_numbers(years):
    shutil.rmtree(years.src[3])
    years.rc = {1: 1}
    code, out = years.run("--run-preset", "P", "--rows", years.rows(years.csv, [3, 4]))
    assert code == 1 and years.sources() == [str(years.src[4])]
    assert re.findall(r"^  \[(\d)\] mode 7 \| ([a-z ]+) \|", years.log(), re.M) == \
        [("3", "source not found"), ("4", "failed")]


def test_each_row_keeps_its_own_options(years):
    write_csv(years.csv, HEAD7, [f'"{d}",,7,tiff2jxl,TIFF{n},JXL{n}'
                                 for n, d in years.src.items()])
    code, out = years.run("--run-preset", "P", "--rows", years.rows(years.csv, [4, 2]))
    assert code == 0 and [(c[c.index("--export-subfolder") + 1],
                           c[c.index("--export-jxl-folder") + 1]) for c in years.calls] == \
        [("TIFF4", "JXL4"), ("TIFF2", "JXL2")]


def test_all_rows_chosen_and_dry_run_and_overwrite(years):
    f = years.rows(years.csv, [2, 1, 4, 3])
    code, out = years.run("--run-preset", "P", "--rows", f, "--dry-run")
    assert code == 0 and years.sources() == [str(years.src[n]) for n in (2, 1, 4, 3)]
    assert all("--dry-run" in c for c in years.calls)
    assert "4 of 4 chosen, 0 off" in out and "ROWS SWITCHED OFF" not in years.log()
    code, out = years.run("--run-preset", "P", "--rows", years.rows(years.csv, [2]), "--overwrite")
    assert code == 0 and years.sources() == [str(years.src[2])]
    assert "--overwrite" in years.calls[0]


def test_without_rows_nothing_speaks_of_rows(years):
    code, out = years.run("--run-preset", "P")
    assert code == 0 and years.sources() == [str(d) for d in years.src.values()]
    for text in (out, years.log()):
        assert not re.search(r"row \d+ \||Rows (of|chosen)|ROWS|chosen|  off", text), text
    assert "[1/4] 7 | " in out or "[1/4] Mode 7 | " in out


BAD = {
    "no row": ({"run": []}, "chooses no row"),
    "run is no list": ({"run": 1}, "chooses no row"),
    "a row twice": ({"run": [2, 1, 2]}, "chooses a row twice"),
    "row 0": ({"run": [0, 1]}, "chooses row 0, and the folder list has rows 1 to 4"),
    "a row past the end": ({"run": [5]}, "chooses row 5"),
    "a negative row": ({"run": [-1]}, "chooses row -1"),
    "true for a number": ({"run": [True]}, "chooses row True"),
    "a text for a number": ({"run": ["1"]}, "chooses row '1'"),
    "1.0 for a number": ({"run": [1.0]}, "chooses row 1.0"),
    "another preset": ({"preset": "Q"}, "made for the preset 'Q', not for 'P'"),
    "no preset": ({"preset": ...}, "not one this version knows"),
    "a later schema": ({"schema": 2}, "not one this version knows"),
    "schema true": ({"schema": True}, "not one this version knows"),
    "one more key": ({"only": 1}, "not one this version knows"),
    "an empty list": ({"list": []}, "it changed since"),
    "list null": ({"list": None}, "it changed since"),
}


@pytest.mark.parametrize("case", BAD)
def test_a_wrong_rows_file_starts_nothing(years, case):
    change, words = BAD[case]
    f = years.rows(years.csv, **{"run": [1], **change})
    said = refused(years, *years.run("--run-preset", "P", "--rows", f))
    assert words in said and "Nothing was started" in said, said


@pytest.mark.parametrize("content", [None, b"", b"{", b"[]", b"\xff\xfe\x00", b"null",
                                     b"[" * 200_000], ids=lambda c: str(c)[:12])
def test_a_rows_file_that_cannot_be_read_starts_nothing(years, content):
    f = years.tmp / "r.json"
    if content is not None:
        f.write_bytes(content)
    said = refused(years, *years.run("--run-preset", "P", "--rows", f))
    assert "cannot be read" in said or "not one this version knows" in said, said


def test_rows_needs_a_preset_with_a_list(years):
    refused(years, *years.run("--rows", years.rows(years.csv, [1])))
    refused(years, *years.run("--list-presets", "--rows", years.rows(years.csv, [1])))
    # an empty name is no "all rows"
    refused(years, *years.run("--run-preset", "P", "--rows", ""))
    years.presets(P=preset(folder=years.src[1], mode=7))
    said = refused(years, *years.run("--run-preset", "P", "--rows", years.rows(years.csv, [1])))
    assert "this preset has none" in said


def test_the_help_does_not_name_it(years):
    code, out = years.run("--help")
    assert code == 0 and "--run-preset" in out and "--rows" not in out


def _row(d, tail="7,tiff2jxl,TIFF16,16B_JXL"):
    return f'"{d}",,{tail}'


CHANGES = {
    "another order": lambda k: [_row(k.src[n]) for n in (2, 1, 3, 4)],
    "one row less": lambda k: [_row(k.src[n]) for n in (1, 2, 3)],
    "one row more": lambda k: [_row(k.src[n]) for n in (1, 2, 3, 4)] + [_row(k.tmp / "2028")],
    "another mode": lambda k: [_row(k.src[1], "6,tiff2jxl,,16B_JXL")]
    + [_row(k.src[n]) for n in (2, 3, 4)],
    "another output folder": lambda k: [_row(k.src[n]) for n in (1, 2, 3)]
    + [_row(k.src[4], "7,tiff2jxl,TIFF16,other")],
    "cut in the middle": lambda k: [_row(k.src[1]), _row(k.src[2]), f'"{str(k.src[3])[:-2]}"'],
}


@pytest.mark.parametrize("case", CHANGES)
def test_a_list_that_changed_starts_nothing(years, case):
    """Also when the row that changed is not one of the chosen ones."""
    f = years.rows(years.csv, [2])
    write_csv(years.csv, HEAD7, CHANGES[case](years))
    said = refused(years, *years.run("--run-preset", "P", "--rows", f))
    assert "it changed since" in said, said


def test_a_list_the_wizard_refuses_is_refused_as_ever(years):
    f = years.rows(years.csv, [1])
    text = years.csv.read_text(encoding="utf-8-sig")
    years.csv.write_text(text.replace(",", ";"), encoding="utf-8")
    assert "not ','" in refused(years, *years.run("--run-preset", "P", "--rows", f))
    years.csv.unlink()
    assert "is gone" in refused(years, *years.run("--run-preset", "P", "--rows", f))


def test_relative_paths_and_comment_and_empty_rows(years):
    """A number counts the rows the wizard reads: no comment, no empty line."""
    write_csv(years.csv, HEAD7, ["# a note,,,,,", "2024,,7,tiff2jxl,TIFF16,16B_JXL", ",,,,,",
                                 "2025,,7,tiff2jxl,TIFF16,16B_JXL", "",
                                 "#2026,,7,tiff2jxl,TIFF16,16B_JXL",
                                 "2027,,7,tiff2jxl,TIFF16,16B_JXL"])
    code, out = years.run("--run-preset", "P", "--rows", years.rows(years.csv, [3, 1]))
    assert code == 0 and years.sources() == [str(years.src[4]), str(years.src[1])], out


# -- the checks see every row: each list is refused whole, so also with a row off

def _two_rows_on_one_file(k):
    for d in ("a", "b"):
        (k.tmp / d).mkdir()
        (k.tmp / d / "DSC_1.tif").write_bytes(b"x")
    return ["a,out,2,tiff2jxl", "b,out,2,tiff2jxl"]


def _a_source_in_a_source(k):
    (k.tmp / "a" / "in").mkdir(parents=True)
    return ["a,,3,tiff2jxl", "a/in,,3,tiff2jxl"]


def _a_row_that_feeds_another(k):
    for d in ("a", "b"):
        (k.tmp / d).mkdir()
        (k.tmp / d / f"{d}.jxl").write_bytes(b"x")
    return ["a,b,2,jxl2jxl", "b,c,2,jxl2jxl"]


def _mode_7_without_a_folder_name(k):
    (k.tmp / "a" / "_EXPORT" / "TIFF16").mkdir(parents=True)
    (k.tmp / "b" / "_EXPORT" / "TIFF16").mkdir(parents=True)
    return ["a/_EXPORT/TIFF16,,7,tiff2jxl", "b,,7,tiff2jxl"]


def _an_in_place_row(k):
    for d in ("a", "b"):
        (k.tmp / d).mkdir()
        (k.tmp / d / f"{d}.jxl").write_bytes(b"x")
    return ["a,,8,jxl2jxl", "b,c,2,jxl2jxl"]


CHECKS = {"two rows on one file": (_two_rows_on_one_file, "same output"),
          "a source in a source": (_a_source_in_a_source, "Refusing to run unattended: split"),
          "a row that feeds another": (_a_row_that_feeds_another, "reads folders that another"),
          "mode 7 without a folder name": (_mode_7_without_a_folder_name, "mode-7 Sources"),
          "a row that replaces its JXLs": (_an_in_place_row, "recompresses JXLs in place")}


@pytest.mark.parametrize("run", ([1], [2], [2, 1], None), ids=("1", "2", "2,1", "all"))
@pytest.mark.parametrize("guard", (True, False), ids=("guard", "no guard"))
@pytest.mark.parametrize("case", CHECKS)
def test_a_refused_list_stays_refused_with_a_row_off(kit, case, guard, run):
    make, words = CHECKS[case]
    rows = make(kit)
    csv = write_csv(kit.tmp / "l.csv", "Source,Destination,Mode,Direction", rows)
    origin = "jxl" if "jxl2jxl" in rows[0] else "tiff"
    kit.presets(P=preset(csv, origin=origin,
                         kind="jxl_recompress" if origin == "jxl" else "jxl_tiff_encoder",
                         last_overwrite_guard=guard))
    args = []
    if run:
        f = kit.tmp / "r.json"
        f.write_text(json.dumps({"schema": 1, "preset": "P", "run": run,
                                 "list": kit.list_of(csv, origin)}), encoding="utf-8")
        args = ["--rows", f]
    said = refused(kit, *kit.run("--run-preset", "P", *args))
    assert words in said, said


def test_the_folder_of_mode_7_is_taken_from_all_rows(kit):
    """Rows that name TWO export folders in their Source: no folder name for the
    run. With one row off the other must not get one it had not in the full list."""
    for d in ("a/_EXPORT/TIFF16", "b/_EXPORT/Adobe"):
        (kit.tmp / d).mkdir(parents=True)
    csv = write_csv(kit.tmp / "l.csv", "Source,Destination,Mode,Direction",
                    ["a/_EXPORT/TIFF16,,7,tiff2jxl", "b/_EXPORT/Adobe,,7,tiff2jxl"])
    kit.presets(P=preset(csv))
    code, out = kit.run("--run-preset", "P")
    assert code == 0, out
    whole = list(kit.calls)
    code, out = kit.run("--run-preset", "P", "--rows", kit.rows(csv, [2]))
    assert code == 0 and kit.calls == [whole[1]], (kit.calls, whole)


# ---- a preset of one folder ends with the totals of a list of one row --------

def _block(text):
    """The end block without what differs: the log's own name and time."""
    text = text[text.index("=" * 75):]
    return re.sub(r"\d{8}_\d{6}_\d+\.log", "LOG", text)


@pytest.mark.parametrize("rc", (0, 1, 2, 3, -1, 130, "stop", "stop 2", "stop killed"))
@pytest.mark.parametrize("dry", (False, True), ids=("run", "dry"))
def test_one_folder_ends_like_a_list_of_one_row(kit, rc, dry):
    d = kit.tmp / HOSTILE
    d.mkdir()
    (d / "a.tif").write_bytes(b"x")
    csv = write_csv(kit.tmp / "l.csv", "Source,Destination,Mode,Direction",
                    [f'"{d}",,3,tiff2jxl'])
    kit.presets(ONE=preset(folder=d, mode=3), LIST=preset(csv))
    kit.rc = {1: rc}
    more = ["--dry-run"] if dry else []
    code1, out1 = kit.run("--run-preset", "LIST", *more)
    log1 = kit.log()
    shutil.rmtree(kit.tmp / "wizard_logs")
    code2, out2 = kit.run("--run-preset", "ONE", *more)
    assert (code2, _block(kit.log())) == (code1, _block(log1))
    # on the screen the block stands at the end too
    assert _block(out2) == _block(out1), out2
    assert "--summary-json" in kit.calls[0]
    assert kit.log().count("TOTAL files") == 1


def test_one_folder_whose_output_folder_cannot_be_made(kit):
    """Mode 2 below a file: the script is never started, and the totals are those
    of a list whose script fails there."""
    d = kit.tmp / HOSTILE
    d.mkdir()
    (kit.tmp / "file").write_text("x")
    kit.presets(P=preset(folder=d, mode=2,
                         last_mode_config={"output_dir": str(kit.tmp / "file" / "out")}))
    code, out = kit.run("--run-preset", "P")
    assert code == 1 and not kit.calls and "Cannot create output folder" in out
    assert "Manifest complete: 1 entries - 0 ok, 1 with failures" in " ".join(
        out.replace("\u2014", "-").split()), out[-2000:]
    assert re.search(r"^  TOTAL files +0 +0 +0 +0 +0$", kit.log(), re.M), kit.log()


def test_a_menu_run_of_one_folder_is_as_it_was(kit, monkeypatch):
    kit.presets()
    menu = kit.w.InteractiveMenu(kit.w.ConfigManager(), None)
    monkeypatch.setattr(kit.w, "WRAPPER_LOG_DIR", kit.tmp / "none")
    (kit.tmp / "a.tif").write_bytes(b"x")
    assert menu.execute_workflow({"origin_format": "tiff", "dest_format": "jxl", "mode": 3,
                                  "conversion_type": "jxl_tiff_encoder", "workers": 1,
                                  "input_dir": str(kit.tmp), "advanced_options": {},
                                  "extra_options": {}, "mode_config": {}}, {}) is True
    out = kit.capsys.readouterr().out
    assert "completed successfully" in out and "TOTAL files" not in out
    assert "--summary-json" not in kit.calls[0] and not (kit.tmp / "none").exists()


# ---- the real thing ---------------------------------------------------------

class Real:
    def __init__(self, root):
        self.root, self.home = root, root / "home"
        self.home.mkdir(parents=True)
        self.lib = root / HOSTILE
        self.config = self.home / ".jxl_tools_config.json"

    def make(self):
        """Three years of one photo; masters, and small sRGB copies of them."""
        for n, y in enumerate(YEARS, 1):
            write_tiff(self.lib / y / "祭り [x]" / "_EXPORT" / "TIFF16" / f"DSC ({n}).tif", n,
                       taken=f"{y}:01:01 10:00:00", date=1.7e9 + n)
        head = HEAD7 + ",OutputICC,Resize"
        self.csv = {}
        for name, tail, way in (("MASTERS", "TIFF16,16B_JXL", "tiff2jxl"),
                                ("SMALL", "16B_JXL,JXL_small,sRGB,long:100", "jxl2jxl")):
            self.csv[name] = write_csv(self.root / f"{name}.csv",
                                       HEAD7 if name == "MASTERS" else head,
                                       [f'"{self.lib / y}",,7,{way},{tail}' for y in YEARS])
        self.config.write_text(json.dumps({"presets": {
            "MASTERS": preset(self.csv["MASTERS"]),
            "SMALL": preset(self.csv["SMALL"], origin="jxl", kind="jxl_recompress",
                            last_distance=1.0)}}), encoding="utf-8")
        return self

    def run(self, name, run=None, *more):
        if run:
            f = self.root / "rows.json"
            f.write_text(json.dumps({"schema": 1, "preset": name, "run": run,
                                     "list": list_of(load("jxl_photo"), self.csv[name],
                                                     "tiff" if name == "MASTERS" else "jxl")}),
                         encoding="utf-8")
            more = ("--rows", str(f), *more)
        r = subprocess.run([sys.executable, str(SCRIPTS / "jxl_photo.py"), "--run-preset", name,
                            *more], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", stdin=subprocess.DEVNULL, timeout=900,
                           env={**env(self.root), "USERPROFILE": str(self.home),
                                "HOME": str(self.home)})
        return r.returncode, r.stdout + r.stderr

    def made(self):
        return sorted(str(f.relative_to(self.lib)) for f in self.lib.rglob("*.jxl"))

    def shot(self):
        """{file: (its pixels, its tags)}; without what tells when or where."""
        tags = subprocess.run(["exiftool", "-j", "-G1", "-a", "-r", "-ext", "jxl", "-charset",
                               "filename=utf8", "-x", "System:all", "-x", "ExifToolVersion",
                               "-x", "XMP-xmpMM:all", "-x", "XMP-xmp:all", "-@", "-"],
                              input=f"{self.lib}\n", text=True, encoding="utf-8",
                              capture_output=True).stdout
        out = {}
        for d in json.loads(tags):
            f = d.pop("SourceFile")
            rel = os.path.relpath(f, self.lib)
            d = json.loads(json.dumps(d, ensure_ascii=False).replace(
                json.dumps(str(self.lib), ensure_ascii=False)[1:-1], "LIB"))
            # the source's path, and the sum of a JXL whose History has a time
            d["XMP-dc:Relation"] = [v for v in d.get("XMP-dc:Relation", [])
                                    if not str(v).startswith(("jxlphoto-src:", "jxlphoto-srcsum:"))]
            px = subprocess.run(["djxl", f, "-", "--output_format", "ppm"], capture_output=True)
            assert px.returncode == 0 and px.stdout, px.stderr
            out[rel] = (hash(px.stdout), d)
        return out


@needs_tools
def test_off_then_all_on_is_one_plain_run(tmp_path):
    a, b = Real(tmp_path / "a").make(), Real(tmp_path / "b").make()
    assert a.run("MASTERS", None, "--dry-run")[0] == 0          # the first start notes the tools
    before = a.config.read_bytes()
    code, out = a.run("MASTERS", [3, 1], "--dry-run")
    assert code == 0 and "row 3 | " in out and a.made() == [], out[-2000:]
    code, out = a.run("MASTERS", [3, 1])
    assert code == 0, out[-3000:]
    assert {p.split(os.sep)[0] for p in a.made()} == {"2024", "2026"} and len(a.made()) == 2
    assert a.config.read_bytes() == before, "the presets file changed"
    # the copies: another order, and a year whose masters are not there yet
    for name, run in (("SMALL", [2, 3]), ("MASTERS", None), ("SMALL", None)):
        code, out = a.run(name, run)
        assert code == 0, (name, out[-3000:])
    for name in ("MASTERS", "SMALL"):
        assert b.run(name)[0] == 0
    one, plain = a.shot(), b.shot()
    assert len(plain) == 6 and one == plain


@needs_tools
def test_a_preset_of_one_folder_for_real(tmp_path):
    k = Real(tmp_path).make()
    d = k.lib / "2024" / "祭り [x]" / "_EXPORT" / "TIFF16"
    cfg = json.loads(k.config.read_text(encoding="utf-8"))
    cfg["presets"]["ONE"] = preset(folder=d, mode=3)
    k.config.write_text(json.dumps(cfg), encoding="utf-8")

    def total(out):
        assert out.count("TOTAL files") == 1 and "Combined log:" in out, out[-3000:]
        log = out.split("Combined log:")[1].split("\n")[1].strip()
        with open(log, encoding="utf-8") as f:
            text = f.read()
        assert f"  [1] mode 3 | ok | {d}\n" in text
        return [int(n) for n in re.search(r"^  TOTAL files(.*)$", text, re.M)[1].split()]
    for more, want in ((["--dry-run"], [1, 0, 0, 0, 0]), ([], [1, 0, 0, 0, 0]),
                       ([], [0, 0, 1, 0, 0]), (["--overwrite", "--dry-run"], [1, 1, 0, 0, 0])):
        code, out = k.run("ONE", None, *more)
        assert code == 0 and total(out) == want, (more, out[-2500:])

"""3.0.0-dev6: the setting EXCLUDE_FOLDERS of the encoder and the decoder holds
in every run without --exclude-folders. main() put the flag's empty default in
its place, so it held in none. The flag wins when it is given, given empty too.

What the wizard counts and shows is what the run does: the scripts are copied
with the setting changed at their top, as a person changes it, and every plan of
the wizard is compared with a dry run of the very command line it builds.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import jxl_photo as wp
import jxl_tiff_decoder as dec
import jxl_tiff_encoder as enc

REPO = Path(__file__).resolve().parent.parent
SETTING = "EXCLUDE_FOLDERS: tuple = ()"
KINDS = {"tiff": ("jxl_tiff_encoder.py", ".tif", "jxl"), "jxl": ("jxl_tiff_decoder.py", ".jxl", "tiff")}
# folder -> how many files; the setting names OLD and Temp
FOLDERS = {"keep": 1, "OLD": 2, "a/old": 4, "temp": 8, "My OLD ones": 16}
ALL, OWN, NO_KEEP = 31, 17, 30


def _tree(root, ext):
    n = 0
    for d, count in FOLDERS.items():
        (root / d).mkdir(parents=True, exist_ok=True)
        for _ in range(count):
            (root / d / f"p{n}{ext}").write_bytes(b"x")
            n += 1
    return root


def _env(tmp):
    return dict(os.environ, PYTHONUTF8="1", JXLPHOTO_LOG_DIR=str(tmp / "logs"), JXLPHOTO_SETTINGS="",
                PYTHONDONTWRITEBYTECODE="1")


@pytest.fixture(scope="module")
def copy(tmp_path_factory):
    """The toolkit with the setting changed: copy(text) -> its folder."""
    made = {}

    def go(text='("OLD", "Temp")'):
        if text not in made:
            d = made[text] = tmp_path_factory.mktemp("tools")
            for f in REPO.glob("jxl_*.py"):
                shutil.copy2(f, d / f.name)
            for f in ("jxl_tiff_encoder.py", "jxl_tiff_decoder.py"):
                s = (d / f).read_text("utf-8")
                assert s.count(SETTING) == 1
                (d / f).write_text(s.replace(SETTING, f"EXCLUDE_FOLDERS: tuple = {text}"), "utf-8")
        return made[text]
    return go


def _found(tools, script, tree, tmp, *args, code=0):
    r = subprocess.run([sys.executable, str(tools / script), str(tree), "--mode", "8", "--dry-run",
                        *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=_env(tmp), stdin=subprocess.DEVNULL, timeout=120)
    out = r.stdout + r.stderr
    if code == 2:
        assert r.returncode == 2, out[-1500:]
        return out
    return int(re.search(r"(?:Files found|JXL files found|Found)\D*(\d+)", out)[1])


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("setting, args, n", [
    ('("OLD", "Temp")', [], OWN),
    ('["old", " TEMP "]', [], OWN),
    ('("OLD;Temp",)', [], OWN),              # one text in the tuple
    ('("OLD;temp")', [], OWN),              # one text: a comma forgotten
    ('("OLD", "Temp")', ["--exclude-folders", "keep"], NO_KEEP),
    ('("OLD", "Temp")', ["--exclude-folders", ""], ALL),
    ('("OLD", "Temp")', ["--exclude-folders="], ALL),
    ('("OLD", "Temp")', ["--exclude-folders", " ; "], ALL),
    ("()", [], ALL), ("None", [], ALL)])
def test_the_setting_holds_until_the_flag_is_given(copy, tmp_path, kind, setting, args, n):
    script, ext, _dest = KINDS[kind]
    assert _found(copy(setting), script, _tree(tmp_path / "t", ext), tmp_path, *args) == n


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("setting", ['("a/old",)', r'(r"D:\Photos\OLD",)', "(5,)", "7"])
def test_a_setting_that_is_no_name_ends_the_run(copy, tmp_path, kind, setting):
    script, ext, _dest = KINDS[kind]
    tree = _tree(tmp_path / "t", ext)
    said = _found(copy(setting), script, tree, tmp_path, code=2)
    assert "EXCLUDE_FOLDERS takes folder NAMES" in said and "Traceback" not in said
    assert _found(copy(setting), script, tree, tmp_path, "--exclude-folders", "OLD;temp") == OWN


@pytest.mark.parametrize("mod", [enc, dec])
def test_a_run_leaves_nothing_for_the_next_one(mod, tmp_path, monkeypatch):
    """Two runs in one process: the flag of the first is not the second's."""
    root = _tree(tmp_path / "t", ".tif" if mod is enc else ".jxl")
    monkeypatch.setattr(mod, "LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr(mod, "EXCLUDE_FOLDERS", ("OLD", "Temp"))
    if mod is enc:                      # taken when the script is loaded
        assert enc._RUN_DEFAULTS["EXCLUDE_FOLDERS"] == ()
        monkeypatch.setitem(enc._RUN_DEFAULTS, "EXCLUDE_FOLDERS", ("OLD", "Temp"))
    used = []
    for args in ([], ["--exclude-folders", "keep"], [], ["--exclude-folders", ""], []):
        monkeypatch.setattr(sys, "argv", [mod.__file__, str(root), "--mode", "8", "--dry-run", *args])
        try:
            mod.main()
        except SystemExit:
            pass
        used.append(mod.EXCLUDE_FOLDERS)
    assert used == [("old", "temp"), ("keep",), ("old", "temp"), (), ("old", "temp")]


# --- the wizard -----------------------------------------------------------------------------------

DRIVER = r'''
import json, sys
from pathlib import Path
import jxl_photo as wp
tree, home, origin, dest = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
wp.ConfigManager._get_config_path = lambda self: home / "config.json"
cfg = wp.ConfigManager(); menu = wp.InteractiveMenu(cfg, wp.DependencyChecker(cfg))
script = str(Path(wp.__file__).with_name(sys.argv[5])); out = {}
def one(name, wf, manifest=False):
    wf = dict({"origin_format": origin, "dest_format": dest, "input_dir": str(tree), "mode_config": {}}, **wf)
    cmd = menu.build_child_cmd(script, origin, dest, str(tree), None, 8, 1, wf, {}, manifest=manifest, quiet=True)
    out[name] = {"count": menu._count_origin_files(wf, 8), "argv": [str(x) for x in cmd[2:]],
                 "words": wp._exclusion_words(wf.get("exclude_folders"), origin, dest)}
one("never asked", {})
one("none", {"exclude_folders": ""})
one("own names", {"exclude_folders": "keep"})
one("expert flag", {"expert_flags": "--exclude-folders keep"})
one("expert flag, empty", {"expert_flags": '--exclude-folders ""'})
for cell, row in (("row, no cell", {}), ("row, -", {"excludefolders": "-"}), ("row, empty", {"excludefolders": ""}),
                  ("row, keep", {"excludefolders": "keep"})):
    opts, why = wp._parse_manifest_row_options(row, wp._direction(origin, dest), str)
    assert why is None, why
    base = {"origin_format": origin, "dest_format": dest, "exclude_folders": None, "mode_config": {}}
    one(cell, wp._row_effective_options(base, {}, opts, origin, dest)[0], True)
print(json.dumps(out))
'''
WANT = {"never asked": OWN, "none": ALL, "own names": NO_KEEP, "expert flag": NO_KEEP,
        "expert flag, empty": ALL, "row, no cell": OWN, "row, -": ALL, "row, empty": OWN,
        "row, keep": NO_KEEP}


@pytest.fixture(scope="module", params=list(KINDS))
def plans(request, copy, tmp_path_factory):
    script, ext, dest = KINDS[request.param]
    tmp, tools = tmp_path_factory.mktemp("plans"), copy()
    tree = _tree(tmp / "t [x]", ext)
    (tmp / "driver.py").write_text(DRIVER, "utf-8")
    r = subprocess.run([sys.executable, str(tmp / "driver.py"), str(tree), str(tmp), request.param,
                        dest, script], capture_output=True, text=True, encoding="utf-8",
                       env=dict(_env(tmp), PYTHONPATH=str(tools)), stdin=subprocess.DEVNULL,
                       timeout=300)
    assert r.returncode == 0, r.stderr[-3000:]
    return tools, script, tmp, json.loads(r.stdout.splitlines()[-1])


@pytest.mark.parametrize("name", WANT)
def test_what_the_wizard_counts_is_what_the_run_takes(plans, name):
    tools, script, tmp, out = plans
    p = out[name]
    r = subprocess.run([sys.executable, str(tools / script), *p["argv"], "--dry-run"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=_env(tmp), stdin=subprocess.DEVNULL, timeout=120)
    ran = int(re.search(r"(?:Files found|JXL files found|Found)\D*(\d+)", r.stdout + r.stderr)[1])
    assert (p["count"], ran) == (WANT[name], WANT[name]), p


def test_the_words_of_the_review(plans):
    _tools, script, _tmp, out = plans
    assert out["never asked"]["words"] == f"OLD;Temp (EXCLUDE_FOLDERS in {script})"
    assert out["none"]["words"] == f"none (not EXCLUDE_FOLDERS in {script})"
    assert out["own names"]["words"] == "keep"


def _wizard(tmp_path, monkeypatch, setting, last=None):
    monkeypatch.setattr(wp.ConfigManager, "_get_config_path", lambda self: tmp_path / "c.json")
    monkeypatch.setattr(enc, "EXCLUDE_FOLDERS", setting)
    cfg = wp.ConfigManager()
    cfg.config.last_exclude_folders = last
    cfg.config.task_memory = {"archive_tiff": {"last_exclude_folders": last}}
    return wp.InteractiveMenu(cfg, wp.DependencyChecker(cfg))


@pytest.mark.parametrize("setting, last, typed, want, flag", [
    (("OLD", "b"), None, None, None, None),         # Enter: the setting is shown and holds
    (("OLD", "b"), None, "-", "", ""),              # none, against the setting: said with the flag
    (("OLD", "b"), None, "x", "x", "x"),
    (("OLD", "b"), "", None, "", ""),               # the last answer of the task was "none"
    (("OLD", "b"), "x;y", None, "x;y", "x;y"),
    ((), None, None, None, None), ((), None, "-", None, None), ((), "", None, None, None)])
def test_the_question_of_the_wizard(tmp_path, monkeypatch, setting, last, typed, want, flag):
    menu = _wizard(tmp_path, monkeypatch, setting, last)
    menu._ui = wp.ScriptedUI({"job.folder": str(tmp_path), "job.exclude": typed})
    wf = {"origin_format": "tiff", "dest_format": "jxl", "_task": "archive_tiff"}
    assert menu._wizard_select_files(wf)
    assert wf["exclude_folders"] == want
    cmd = menu.build_child_cmd("x.py", "tiff", "jxl", str(tmp_path), None, 8, 1, wf, {},
                               manifest=False)
    assert (cmd[cmd.index("--exclude-folders") + 1] if "--exclude-folders" in cmd else None) == flag


def test_a_remembered_none_survives_the_disk(tmp_path, monkeypatch):
    menu = _wizard(tmp_path, monkeypatch, ("OLD",), "x")
    menu.config.config.last_exclude_folders = ""
    menu.config.save_config()
    assert wp.ConfigManager().config.last_exclude_folders == ""


@pytest.mark.parametrize("asked, clash", [(None, 0), ("", 1), ("keep", 1), ("a;b", 0)])
def test_the_collision_walk_leaves_out_what_the_run_does(tmp_path, monkeypatch, asked, clash):
    menu = _wizard(tmp_path, monkeypatch, ("A",))
    for d in ("a", "b"):
        (tmp_path / "t" / d).mkdir(parents=True)
        (tmp_path / "t" / d / "p.tif").write_bytes(b"x")
    found = menu._manifest_output_collisions(
        [(str(tmp_path / "t"), str(tmp_path / "out"), 2)], {".tif"}, origin="tiff", dest="jxl",
        row_excludes=[asked])
    assert len(found) == clash, found

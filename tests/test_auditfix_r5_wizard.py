"""Round R5 of the 2026-11-30 audit fixes (v2.31.1-dev8): the wizard says and
sends what the child does.

Each test fails on v2.31.1-dev7 (the controls named in the round's report
excepted). Folders carry Japanese characters, [ ], a space and % (AGENTS.md);
the config lives in tmp_path, never the owner's.
"""

import builtins
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or REPO)
sys.path.insert(0, str(SCRIPTS))
import jxl_photo as wp  # noqa: E402

HOSTILE = "250118_吾妻山公園_菜の花 [FINAL] 100%off %d"
STATUS = {k: True for k in ("cjxl", "djxl", "exiftool", "magick", "tifffile",
                            "pillow", "imagecodecs")}


@pytest.fixture
def menu(tmp_path, monkeypatch):
    monkeypatch.setattr(wp.ConfigManager, "_get_config_path",
                        lambda self: tmp_path / ".jxl_tools_config.json")
    monkeypatch.setattr(wp, "RICH_AVAILABLE", False)

    def no_input(*_a, **_k):
        raise AssertionError("input() called outside the UI layer")
    monkeypatch.setattr(builtins, "input", no_input)
    cfg = wp.ConfigManager()
    m = wp.InteractiveMenu(cfg, wp.DependencyChecker(cfg))
    m._ui = wp.ScriptedUI({})
    return m


@pytest.fixture
def launched(monkeypatch):
    calls = []
    monkeypatch.setattr(wp.InteractiveMenu, "_stream_child",
                        lambda self, cmd, *a, **k: (calls.append(list(map(str, cmd))), 0)[1])
    return calls


@pytest.fixture
def hhmm(monkeypatch):
    asked = []

    def _hhmm(self, headline, body):
        asked.append((headline, body))
        return True
    monkeypatch.setattr(wp.InteractiveMenu, "_confirm_hhmm", _hhmm)
    return asked


def _lib(tmp_path, *parts):
    p = tmp_path / HOSTILE
    for x in parts:
        p = p / x
    p.mkdir(parents=True, exist_ok=True)
    return p


def _tiff(path):
    """A small 16-bit TIFF: gradient + grain (lesson L5)."""
    import numpy as np
    import tifffile
    h, w = 24, 32
    rng = np.random.default_rng(7)
    grad = np.linspace(2000, 60000, w, dtype=np.float64)[None, :, None]
    img = np.clip(grad + rng.normal(0, 300, (h, w, 3)), 0, 65535).astype(np.uint16)
    tifffile.imwrite(str(path), img, photometric="rgb")
    return path


def _wf(lib, origin="tiff", dest="jxl", conv="jxl_tiff_encoder", mode=1, **extra):
    wf = {"input_dir": str(lib), "origin_format": origin, "dest_format": dest,
          "conversion_type": conv, "mode": mode, "workers": 1, "staging": None,
          "icc_profile": None, "use_ram": True, "compression": None, "bit_depth": None,
          "add_preview": True, "dry_run": False, "advanced_options": {"sync": True},
          "expert_flags": "", "mode_config": {}, "exclude_folders": None,
          "extra_options": {}}
    wf.update(extra)
    return wf


# --- group 1: the expert flags, by the child's whole parse --------------------

def test_a068_quoted_value_after_equals_stays_whole(tmp_path):
    stg = str(_lib(tmp_path, "stg 吾妻 [x]"))
    tokens = wp._split_expert_flags(f'--staging="{stg}" --ram')
    assert tokens == [f"--staging={stg}", "--ram"]
    # a quote inside a word is a character of it (an apostrophe)
    assert wp._split_expert_flags(r"--staging D:\Bob's photos") == [
        "--staging", r"D:\Bob's", "photos"]


@pytest.mark.parametrize("mode", [0, 1, 3, 4, 5, 6, 7, 8])
def test_a027_bare_word_is_refused_before_anything(menu, launched, hhmm, tmp_path, mode):
    lib = _lib(tmp_path, f"m{mode}")
    wf = _wf(lib, mode=mode, expert_flags="stray_out",
             advanced_options={"sync": True, "delete_source": True})
    assert wp._expert_flags_problem("tiff", "jxl", "stray_out")
    assert wp._child_flags("tiff", "jxl", "--ram stray_out") is None
    assert menu.execute_workflow(wf, STATUS) is False
    assert launched == [] and hhmm == []


def test_a027_mode2_bare_word_refused_too(menu, launched, hhmm, tmp_path):
    lib = _lib(tmp_path, "m2")
    wf = _wf(lib, mode=2, expert_flags="stray",
             mode_config={"output_dir": str(tmp_path / "out [1]")})
    assert menu.execute_workflow(wf, STATUS) is False
    assert launched == [] and hhmm == []


def test_a069_empty_subfolder_reaches_the_plan(monkeypatch):
    import jxl_tiff_encoder as enc
    monkeypatch.setattr(enc, "EXPORT_TIFF_SUBFOLDER", "JXL")
    with wp._with_child_marker(enc, None, ""):
        assert enc.EXPORT_TIFF_SUBFOLDER == ""
    assert enc.EXPORT_TIFF_SUBFOLDER == "JXL"


def test_a070_options_screen_checks_the_value(menu):
    o = next(o for o in wp.REGISTRY if o.id == "scan_distance")
    menu._ui = wp.ScriptedUI({"opt.scan_distance": "0,5"})
    assert menu._ask_option_value(o, None, module="jxl_tiff_encoder") is wp._KEEP


def test_a070_job_argv_parsed_by_the_child_before_the_hhmm(menu, launched, hhmm, tmp_path):
    lib = _lib(tmp_path, "argv")
    wf = _wf(lib, workers="abc", advanced_options={"sync": True, "delete_source": True})
    assert menu.execute_workflow(wf, STATUS) is False
    assert launched == [] and hhmm == []
    assert not any("WRAPPER bug" in line for line in menu._ui.output)


def test_a071_maintenance_flag_in_the_expert_flags_refused():
    why = wp._expert_flags_problem("tiff", "jxl", "--restamp-moved")
    assert why and "menu 5" in why


def test_a061_lossy_skipped_from_the_flags_asked_and_no_refuses(menu, launched, hhmm,
                                                               tmp_path):
    lib = _lib(tmp_path, "jpg")
    wf = _wf(lib, origin="jpeg", dest="jxl", conv="convert_lossy", mode=1,
             expert_flags="--delete-source --delete-skipped")
    menu._ui = wp.ScriptedUI({"delete.lossy_skipped": False})
    assert menu._confirm_lossy_delete_skipped(wf) is False
    assert menu._ui.asked == ["delete.lossy_skipped"]


def test_a099_delete_skipped_alone_is_inert():
    wf = {"origin_format": "tiff", "dest_format": "jxl", "mode": 1,
          "advanced_options": {"delete_skipped": True},
          "extra_options": {"restamp_then_sync": True}, "expert_flags": ""}
    assert wp._registry_rule_problem(wf) is None


# --- group 2: the child's settings that change what a job is -----------------

def test_a062_script_delete_source_is_a_delete(menu, launched, hhmm, tmp_path, monkeypatch):
    import jxl_tiff_encoder as enc
    monkeypatch.setattr(enc, "DELETE_SOURCE", True)
    lib = _lib(tmp_path, "del")
    _tiff(lib / "DSC_0001 (2).tif")
    wf = _wf(lib)
    assert wp._job_deletes(wf)
    assert menu.execute_workflow(wf, STATUS) is True
    assert [h for h, _b in hhmm] == ["⚠️  DELETE ORIGINALS MODE"]
    assert "--delete-source" in launched[0] and "--delete-confirm-off" in launched[0]
    session = {"last_input_dir": str(lib), "last_origin_format": "tiff",
               "last_dest_format": "jxl", "last_output_mode": "1",
               "last_conversion_type": "jxl_tiff_encoder"}
    assert wp._job_gates(menu, {}, "preset", session=session, dry_run=False,
                         origin="tiff", dest="jxl", mode=1)


def test_a062_review_says_set_in_the_script(menu, monkeypatch, tmp_path):
    import jxl_tiff_decoder as dec
    monkeypatch.setattr(dec, "DELETE_SOURCE", True)
    lib = _lib(tmp_path, "dec")
    wf = _wf(lib, origin="jxl", dest="tiff", conv="jxl_tiff_decoder", _task="restore_tiff")
    menu._review_init(wf, STATUS)
    rows = {r[0]: r[2] for r in menu._review_rows(wf, STATUS)}
    assert "set in the script" in rows["delete"]


def test_a100_derivative_set_in_the_recompressor_refused_in_place(menu, launched, hhmm,
                                                                   tmp_path, monkeypatch):
    import jxl_recompressor as rec
    monkeypatch.setattr(rec, "OUTPUT_ICC", "sRGB")
    lib = _lib(tmp_path, "rec")
    wf = _wf(lib, origin="jxl", dest="jxl", conv="jxl_recompress", mode=0)
    assert menu.execute_workflow(wf, STATUS) is False
    assert launched == [] and hhmm == []


def test_a052_script_effort_and_distance_reach_a_new_job(menu, monkeypatch, tmp_path):
    import jxl_tiff_encoder as enc
    monkeypatch.setattr(enc, "CJXL_EFFORT", 9)
    monkeypatch.setattr(enc, "CJXL_DISTANCE", 0.3)
    lib = _lib(tmp_path, "eff")
    wf = menu._new_workflow("archive_tiff")
    wf.update(input_dir=str(lib), origin_format="tiff", dest_format="jxl",
              conversion_type="jxl_tiff_encoder", mode=3, _task="archive_tiff")
    menu._review_init(wf, STATUS)
    cmd = menu.build_child_cmd("enc.py", "tiff", "jxl", str(lib), None, 3, 1, wf,
                               wf["advanced_options"], manifest=False, quiet=True)
    flat = " ".join(map(str, cmd))
    assert "--effort 9" in flat and "--distance 0.3" in flat


def test_a052_old_wrapper_values_read_as_not_chosen(tmp_path, monkeypatch):
    path = tmp_path / HOSTILE / ".jxl_tools_config.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"default_effort": 7, "default_quality": 95,
                                "default_distance": 0.05}), encoding="utf-8")
    monkeypatch.setattr(wp.ConfigManager, "_get_config_path", lambda self: path)
    cfg = wp.ConfigManager()
    assert (cfg.config.default_effort, cfg.config.default_quality) == (None, None)
    assert cfg.config.default_distance == 0.05            # the owner's choice stays
    cfg.save_config()
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert "default_effort" not in saved and saved["default_distance"] == 0.05


def test_a081_mode5_preview_reads_the_childs_folder_name(tmp_path, monkeypatch):
    import jxl_tiff_encoder as enc
    monkeypatch.setattr(enc, "JXL_FOLDER_NAME", "MY JXL [5]")
    an = wp.FolderAnalyzer(_lib(tmp_path), "tiff", "jxl")
    maps = an.compute_folder_mappings({"file_distribution": {"sub": 1}}, 5)
    assert maps and maps[0][1].endswith("MY JXL [5]")


# --- group 3: a run's answer never becomes the saved job's rule ---------------

def test_a002_adopt_without_scan_never_saved_nor_replayed(menu, launched, hhmm, tmp_path):
    lib = _lib(tmp_path, "adopt")
    session = {"last_input_dir": str(lib), "last_origin_format": "tiff",
               "last_dest_format": "jxl", "last_output_mode": "6",
               "last_conversion_type": "jxl_tiff_encoder", "last_workers": 1,
               "last_delete_skipped": True, "last_provenance": "adopt",
               "last_adopt_scan": False,
               "last_advanced_options": {"delete_source": True, "delete_skipped": True,
                                         "provenance": "adopt", "adopt_scan": False}}
    menu._ui = wp.ScriptedUI({"session.folder": None, "session.overwrite": "2",
                              "session.dry_run": False, "session.proceed": True})
    menu._run_saved_session(session, STATUS)
    assert launched and "--no-adopt-scan" not in launched[0]
    # and the save of a job that adopted without the scan keeps nothing of it
    wf = _wf(lib, mode=6, advanced_options={"delete_source": True, "provenance": "adopt",
                                            "adopt_scan": False})
    wf["_pending_session_fields"] = {"last_adopt_scan": False, "last_provenance": "adopt"}
    menu._save_last_from_workflow(wf)
    c = menu.config.config
    assert c.last_adopt_scan is None
    assert "adopt_scan" not in (c.last_advanced_options or {})
    assert c.last_provenance == "adopt"


def test_a002_panel_says_delete_already_converted(menu, launched, hhmm, tmp_path, capsys):
    lib = _lib(tmp_path, "panel")
    session = {"last_input_dir": str(lib), "last_origin_format": "tiff",
               "last_dest_format": "jxl", "last_output_mode": "6",
               "last_conversion_type": "jxl_tiff_encoder", "last_workers": 1,
               "last_delete_skipped": True, "last_provenance": "adopt",
               "last_adopt_scan": False,
               "last_advanced_options": {"delete_source": True}}
    menu._ui = wp.ScriptedUI({"session.folder": None, "session.overwrite": "2",
                              "session.dry_run": False, "session.proceed": False})
    menu._run_saved_session(session, STATUS)
    out = capsys.readouterr().out
    assert "Delete already-converted: ON" in out and "Match existing outputs by: adopt" in out


def test_a075_derived_mode7_subfolder_is_not_written_into_the_job(menu, tmp_path):
    src = _lib(tmp_path, "_EXPORT", "JXL")
    wf = {"mode_config": {}, "unattended": False}
    ok = menu._manifest_step_mode7_subfolder(
        wf, [(str(src), str(src), 7)], [None], ["_EXPORT"])
    assert ok and not wf["mode_config"].get("export_subfolder")
    wr, _ar = wp._row_effective_options(wf, {}, None, "tiff", "jxl")
    assert wr["mode_config"]["export_subfolder"] == "JXL"


def test_a074_exclusion_default_is_the_tasks_own(menu, tmp_path):
    lib = _lib(tmp_path, "excl")
    c = menu.config.config
    c.last_exclude_folders = "OLD_TIFFs"            # the last job: another task's
    c.task_memory = {"archive_tiff": {"last_exclude_folders": "OLD_TIFFs"}}
    menu._ui = wp.ScriptedUI({"job.folder": str(lib), "job.exclude": None})
    wf = {"origin_format": "jxl", "dest_format": "tiff", "_task": "restore_tiff"}
    assert menu._wizard_select_files(wf)
    assert wf["exclude_folders"] is None


def test_a121_newer_preset_format_warns(capsys):
    wp._preset_session({"schema": 3, "job": {}, "last_input_dir": "x"})
    assert "newer version" in capsys.readouterr().out


# --- group 4: the saved job checked as a combination --------------------------

def test_a021_conversion_of_another_direction_refused(menu, launched, hhmm, tmp_path):
    session = {"last_origin_format": "jpeg", "last_dest_format": "jxl",
               "last_conversion_type": "jxl_recompress"}
    assert wp._session_number_error(session)
    lib = _lib(tmp_path, "conv")
    wf = _wf(lib, origin="jpeg", dest="jxl", conv="jxl_recompress", mode=0,
             advanced_options={"sync": True, "delete_source": True})
    assert menu.execute_workflow(wf, STATUS) is False
    assert launched == [] and hhmm == []
    with pytest.raises(ValueError):
        menu.build_child_cmd("t.py", "jpeg", "jxl", str(lib), None, 0, 1, wf,
                             wf["advanced_options"], manifest=False, quiet=True)


def test_a063_ask_not_offered_and_refused():
    for oid in ("on_downgrade", "on_regeneration", "on_unknown", "on_scan"):
        o = next(o for o in wp.REGISTRY if o.id == oid)
        assert "ask" not in o.choices
    wf = {"origin_format": "jxl", "dest_format": "jxl", "mode": 1,
          "advanced_options": {"on_unknown": "ask"}, "expert_flags": ""}
    assert "ask" in (wp._registry_rule_problem(wf) or "")


# --- group 5: the config and the presets --------------------------------------

def test_a072_bom_config_reads_and_a_corrupt_one_is_kept(tmp_path, monkeypatch):
    path = tmp_path / HOSTILE / ".jxl_tools_config.json"
    path.parent.mkdir(parents=True)
    monkeypatch.setattr(wp.ConfigManager, "_get_config_path", lambda self: path)
    path.write_bytes(b"\xef\xbb\xbf" + json.dumps(
        {"presets": {"nightly": {"last_input_dir": "x"}}}).encode("utf-8"))
    assert "nightly" in wp.ConfigManager().config.presets
    path.write_text('{"presets": {"nightly": ', encoding="utf-8")
    cfg = wp.ConfigManager()
    assert cfg.config.presets == {}
    kept = list(path.parent.glob(".jxl_tools_config.json.corrupt-*"))
    assert len(kept) == 1 and '"nightly"' in kept[0].read_text(encoding="utf-8")


def test_a073_two_windows_keep_each_others_presets(tmp_path, monkeypatch):
    path = tmp_path / HOSTILE / ".jxl_tools_config.json"
    path.parent.mkdir(parents=True)
    monkeypatch.setattr(wp.ConfigManager, "_get_config_path", lambda self: path)
    one, two = wp.ConfigManager(), wp.ConfigManager()
    one.save_preset("from one", {"last_input_dir": "a"})
    two.save_preset("from two", {"last_input_dir": "b"})
    saved = json.loads(path.read_text(encoding="utf-8"))["presets"]
    assert set(saved) == {"from one", "from two"}
    one.delete_preset("from one")
    saved = json.loads(path.read_text(encoding="utf-8"))["presets"]
    assert set(saved) == {"from two"}


def test_a078_reset_says_the_presets_and_keeps_a_copy(menu, tmp_path):
    menu.config.save_preset("nightly [x]", {"last_input_dir": "a"})
    menu._ui = wp.ScriptedUI({"settings.reset": True})
    assert menu.reset_settings_flow()
    assert any("1 preset(s)" in line for line in menu._ui.output)
    bak = menu.config.config_path.with_name(menu.config.config_path.name + ".bak")
    assert "nightly [x]" in json.loads(bak.read_text(encoding="utf-8"))["presets"]
    assert menu.config.config.presets == {}


# --- group 6: manifests --------------------------------------------------------

def _csv(path, rows):
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


def test_a077_rename_column_alone_refused(menu, tmp_path):
    src = _lib(tmp_path, "m")
    p = _csv(tmp_path / HOSTILE / "m.csv",
             ["Source,Destination,Mode,Direction,RenameFrom",
              f'"{src}","{src}",3,jxl2jxl,ProPhoto'])
    assert menu._load_manifest_entries(str(p), "jxl", "jxl", row_options=[]) is None


def test_a101_repeated_column_and_headless_cell_refused(menu, tmp_path):
    src = _lib(tmp_path, "m")
    p = _csv(tmp_path / HOSTILE / "dup.csv",
             ["Source,Destination,Mode,Direction,Sharpen,Sharpen",
              f'"{src}","{src}",3,jxl2jxl,screen,print'])
    assert menu._load_manifest_entries(str(p), "jxl", "jxl", row_options=[]) is None
    p = _csv(tmp_path / HOSTILE / "stray.csv",
             ["Source,Destination,Mode,Direction",
              f'"{src}","{src}",3,jxl2jxl,long:2048'])
    assert menu._load_manifest_entries(str(p), "jxl", "jxl", row_options=[]) is None


def test_a105_destination_only_where_it_counts(menu, tmp_path):
    src = str(_lib(tmp_path, "row"))
    wf = _wf(src, mode=3)
    cmd = menu.build_child_cmd("enc.py", "tiff", "jxl", src, src, 3, 1, wf,
                               {"sync": True}, manifest=True, quiet=True)
    assert cmd.count(src) == 1
    cmd = menu.build_child_cmd("enc.py", "tiff", "jxl", src, src, 0, 1, wf,
                               {"sync": True}, manifest=True, quiet=True)
    assert cmd.count(src) == 2


def test_a076_row_exit_2_does_not_stop_the_others(menu, hhmm, tmp_path, monkeypatch):
    rows = [str(_lib(tmp_path, f"r{i}")) for i in range(3)]
    calls = []

    def fake(self, cmd, *a, **k):
        calls.append(cmd)
        self._last_child_usage_error = "boom" if len(calls) == 1 else None
        self._last_child_summary = None
        return 2 if len(calls) == 1 else 0
    monkeypatch.setattr(wp.InteractiveMenu, "_stream_child", fake)
    monkeypatch.setattr(wp.InteractiveMenu, "_run_subprocess", fake)
    wf = _wf(rows[0], mode=99, manifest_entries=[(r, r, 3) for r in rows],
             manifest_row_options=[None] * 3)
    assert menu._execute_manifest_workflow(wf, STATUS) is False
    assert len(calls) == 3
    assert not any("WRAPPER bug" in line for line in menu._ui.output)


def test_a076_mode2_destination_is_source_refused_before(menu, hhmm, launched, tmp_path):
    src = str(_lib(tmp_path, "m2"))
    wf = _wf(src, origin="jxl", dest="jxl", conv="jxl_recompress", mode=99,
             manifest_entries=[(src, src, 2)], manifest_row_options=[None])
    assert menu._execute_manifest_workflow(wf, STATUS) is False
    assert launched == []


def test_a106_master_limit_note_on_a_manifest(menu, hhmm, launched, tmp_path, monkeypatch):
    src = str(_lib(tmp_path, "lim"))
    wf = _wf(src, mode=99, distance=0.5, manifest_entries=[(src, src, 3)],
             manifest_row_options=[None],
             advanced_options={"sync": True, "delete_source": True})
    menu._execute_manifest_workflow(wf, STATUS)
    assert any("MASTER_MAX_DISTANCE" in line for line in menu._ui.output)


# --- group 7: the words come from the function that decides --------------------

def test_a049_review_says_in_place_replaces(menu, tmp_path):
    lib = _lib(tmp_path, "ip")
    wf = _wf(lib, origin="jxl", dest="jxl", conv="jxl_recompress", mode=0,
             _task="derive_jxl", effort=7)
    menu._review_init(wf, STATUS)
    rows = {r[0]: r[2] for r in menu._review_rows(wf, STATUS)}
    assert rows["delete"].startswith("REPLACES each source JXL in place")
    assert any("REPLACES" in line for line in menu._summary_info(wf))


def test_a053_single_subfolder_without_root_files_is_not_mode1(tmp_path):
    root = _lib(tmp_path, "auto")
    (root / "photos").mkdir()
    _tiff(root / "photos" / "DSC_0001 (2).tif")
    an = wp.FolderAnalyzer(root, "tiff", "jxl")
    analysis = an.analyze()
    assert analysis["recommended_mode"] not in (0, 1)
    assert an.compute_folder_mappings(analysis, 1) == []


def test_a053_nothing_to_convert(menu, launched, hhmm, tmp_path):
    root = _lib(tmp_path, "empty")
    (root / "photos").mkdir()
    _tiff(root / "photos" / "DSC_0001 (2).tif")
    menu.execute_workflow(_wf(root, mode=1), STATUS)
    out = " ".join(menu._ui.output)
    assert "Nothing to convert" in out and "completed successfully" not in out


def test_a079_auto_mode_never_recommends_in_place_for_jxl(tmp_path):
    root = _lib(tmp_path, "flat")
    (root / "DSC_0001 (2).jxl").write_bytes(b"\xff\x0a")
    an = wp.FolderAnalyzer(root, "jxl", "jxl")
    analysis = an.analyze()
    assert analysis["has_flat_structure"]
    assert analysis["recommended_mode"] not in (0, 8)


def test_a123_mode6_preview_names_the_real_destination(tmp_path):
    root = _lib(tmp_path)
    exp = root / "_EXPORT"
    exp.mkdir()
    _tiff(exp / "DSC_0001 (2).tif")
    an = wp.FolderAnalyzer(root, "tiff", "jxl", "_EXPORT")
    maps = an.compute_folder_mappings(an.analyze(), 6)
    assert maps and Path(maps[0][1]) == exp / wp._export_folder_name("tiff", "jxl")


def test_decision27_hhmm_names_the_task(menu, launched, hhmm, tmp_path):
    lib = _lib(tmp_path, "hh")
    menu.execute_workflow(_wf(lib, origin="jxl", dest="tiff", conv="jxl_tiff_decoder",
                              advanced_options={"sync": True, "delete_source": True}),
                          STATUS)
    assert hhmm and "JXL masters will be DELETED" in hhmm[0][1]


# --- group 8: one folder question ----------------------------------------------

def test_a054_staging_pasted_with_quotes_and_a_variable(menu, tmp_path, monkeypatch):
    stg = _lib(tmp_path, "stg 吾妻 [x]")
    monkeypatch.setenv("JXLPHOTO_R5_STG", str(stg))
    menu._ui = wp.ScriptedUI({"settings.staging": '"%JXLPHOTO_R5_STG%"',
                              "settings.workers": None, "settings.quality": None,
                              "settings.effort": None, "settings.distance": None,
                              "settings.marker": '"_EXPORT"',
                              "settings.thumbnail_tip": None,
                              "settings.update_check": None})
    menu.edit_settings()
    assert menu.config.config.staging_dir == str(stg)
    assert menu.config.config.export_marker == "_EXPORT"


def test_a126_menu6_folder_checked_first_and_dry_run_by_default(menu, launched, tmp_path):
    folder = _lib(tmp_path, "thumbs")
    menu._ui = wp.ScriptedUI({"thumbs.folder": f'"{folder}"', "thumbs.recursive": None,
                              "thumbs.policy": None, "thumbs.dry": None})
    menu.explorer_thumbnail_flow(STATUS)
    assert launched and launched[0][2] == str(folder) and "--dry-run" in launched[0]
    menu._ui = wp.ScriptedUI({"thumbs.folder": str(tmp_path / "gone [x]")})
    menu.explorer_thumbnail_flow(STATUS)
    assert menu._ui.asked == ["thumbs.folder"] and len(launched) == 1


# --- group 9: the verification question of JXL -> JXL ([D]) -------------------

def test_r3s6_no_verify_question_when_the_script_verifies(menu, tmp_path):
    lib = _lib(tmp_path, "ver")
    wf = _wf(lib, origin="jxl", dest="jxl", conv="jxl_recompress", mode=1,
             _task="derive_jxl")
    menu._ui = wp.ScriptedUI({"delete.skipped": False})
    menu._ask_delete_options(wf, collapses=False, scope_label="x")
    assert "delete.verify" not in menu._ui.asked
    wf["delete_source"] = True
    menu._review_init(wf, STATUS)
    rows = {r[0]: r[2] for r in menu._review_rows(wf, STATUS)}
    assert rows.get("verify") == "on (set in the script)"


def test_r3s6_question_back_when_the_script_does_not(menu, tmp_path, monkeypatch):
    import jxl_recompressor as rec
    monkeypatch.setattr(rec, "VERIFY_ROUNDTRIP", False)
    lib = _lib(tmp_path, "ver2")
    wf = _wf(lib, origin="jxl", dest="jxl", conv="jxl_recompress", mode=1,
             _task="derive_jxl")
    menu._ui = wp.ScriptedUI({"delete.verify": False, "delete.skipped": False})
    menu._ask_delete_options(wf, collapses=False, scope_label="x")
    assert "delete.verify" in menu._ui.asked


# --- R4 review S2: the plan names the A-051 twin (real cjxl) ------------------

@pytest.mark.skipif(not shutil.which("cjxl"), reason="needs cjxl")
def test_r4s2_plan_names_the_existing_jpeg_twin(tmp_path):
    import jxl_jpeg_transcoder as tr
    from PIL import Image
    import numpy as np
    folder = _lib(tmp_path, "auto")
    jpg = folder / "DSC_0001 (2).jpeg"
    arr = (np.linspace(0, 255, 32 * 24 * 3).reshape(24, 32, 3)).astype("uint8")
    Image.fromarray(arr).save(str(jpg), quality=90)
    jxl = folder / "DSC_0001 (2).jxl"
    subprocess.run(["cjxl", str(jpg), str(jxl), "--lossless_jpeg=1"], check=True,
                   capture_output=True, stdin=subprocess.DEVNULL)
    args = tr.build_parser().parse_args([str(folder), "--mode", "0"])
    pairs = dict((Path(s).name, Path(o).name)
                 for s, o in tr._planned_pairs(args, read_markers=False))
    assert pairs.get(jxl.name) == jpg.name

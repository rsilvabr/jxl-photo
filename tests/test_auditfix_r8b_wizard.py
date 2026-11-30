"""R8b of the 2026-11-30 audit fixes (v2.31.1-dev12), group 4: the three
should-fix items of the R5 review.

  R5-S1  a policy 'ask' TYPED in the expert flags is refused like the
         wizard's own (`-k typed_ask`).
  R5-S4  a distance/effort/quality CHOSEN in Settings stays chosen when it
         equals the wrapper's old Enter value (`-k chosen_default`).
  R5-S5  the lossy JPEG -> JXL distance is one constant of the wizard
         (`-k lossy_jpeg_distance`).

Each test fails on v2.31.1-dev11 except the controls named in the round's
report. Folders carry Japanese characters, [ ], a space and %; the config
lives in tmp_path, never the owner's.
"""

import builtins
import json
import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import jxl_photo as wp  # noqa: E402

HOSTILE = "250118_吾妻山公園_菜の花 [FINAL] 100%off %d"
STATUS = {k: True for k in ("cjxl", "djxl", "exiftool", "magick", "tifffile",
                            "pillow", "imagecodecs")}


@pytest.fixture
def menu(tmp_path, monkeypatch):
    monkeypatch.setattr(wp.ConfigManager, "_get_config_path",
                        lambda self: tmp_path / HOSTILE / ".jxl_tools_config.json")
    (tmp_path / HOSTILE).mkdir(parents=True, exist_ok=True)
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


def _wf(lib, origin="jxl", dest="jxl", conv="jxl_recompress", mode=1, **extra):
    wf = {"input_dir": str(lib), "origin_format": origin, "dest_format": dest,
          "conversion_type": conv, "mode": mode, "workers": 1, "staging": None,
          "icc_profile": None, "use_ram": True, "compression": None, "bit_depth": None,
          "add_preview": True, "dry_run": False,
          "advanced_options": {"sync": True, "on_downgrade": "copy"},
          "expert_flags": "", "mode_config": {}, "exclude_folders": None,
          "extra_options": {}, "distance": 1.0}
    wf.update(extra)
    return wf


# --- R5-S1: an 'ask' typed in the expert flags ---------------------------------

@pytest.mark.parametrize("flags", ["--on-downgrade ask", "--on-downgrade=ask",
                                   "--on-scan ask --on-unknown copy",
                                   "--on-regeneration skip --on-regeneration ask"])
def test_typed_ask_is_refused_before_the_hhmm(menu, launched, hhmm, tmp_path, flags):
    lib = _lib(tmp_path, "rec [x]")
    wf = _wf(lib, expert_flags=flags)
    why = wp._registry_rule_problem(wf)
    assert why and "ask" in why and "typed in the expert flags" in why, why
    assert menu.execute_workflow(wf, STATUS) is False
    assert launched == [] and hhmm == []


@pytest.mark.parametrize("flags", ["--on-downgrade skip", "--on-downgrade ask --on-downgrade skip",
                                   "--on-scan convert", ""])
def test_typed_ask_control_other_values_run(menu, launched, tmp_path, flags):
    """Control: no 'ask' in the child's parse (the last of a repeated flag
    wins) — the run goes on (passes on the base too)."""
    lib = _lib(tmp_path, "rec2 [x]")
    wf = _wf(lib, expert_flags=flags)
    assert wp._registry_rule_problem(wf) is None
    assert menu.execute_workflow(wf, STATUS) is True
    assert launched


def test_typed_ask_reads_the_childs_parse_not_the_spelling():
    assert wp._flags_ask_policies("--on-downgrade=ask", "jxl", "jxl") == ["--on-downgrade"]
    assert wp._flags_ask_policies("--on-downgrade ask --on-downgrade copy", "jxl", "jxl") == []
    assert wp._flags_ask_policies("--on-downgrade ask stray", "jxl", "jxl") == []
    assert wp._flags_ask_policies("--on-downgrade ask", None, None) == []
    # another direction has no such policy
    assert wp._flags_ask_policies("--effort 7", "tiff", "jxl") == []


def test_typed_ask_refused_on_a_preset_replay(menu, launched, hhmm, tmp_path):
    lib = _lib(tmp_path, "preset [x]")
    session = {"last_input_dir": str(lib), "last_origin_format": "jxl",
               "last_dest_format": "jxl", "last_output_mode": "1",
               "last_conversion_type": "jxl_recompress", "last_workers": 1,
               "last_distance": 1.0, "last_expert_flags": "--on-unknown ask",
               "last_advanced_options": {"sync": True, "on_downgrade": "copy"}}
    menu._ui = wp.ScriptedUI({"session.folder": None, "session.overwrite": "2",
                              "session.dry_run": False, "session.proceed": True})
    menu._run_saved_session(session, STATUS)
    assert launched == [] and hhmm == []


# --- R5-S4: a value chosen in Settings stays chosen ----------------------------

_SETTINGS_ENTER = {"settings.staging": None, "settings.workers": None,
                   "settings.quality": None, "settings.effort": None,
                   "settings.distance": None, "settings.marker": None,
                   "settings.thumbnail_tip": None, "settings.update_check": None}


def test_chosen_default_distance_survives_a_reload(menu, tmp_path, monkeypatch):
    import jxl_tiff_encoder as enc
    monkeypatch.setattr(enc, "CJXL_DISTANCE", 0.05)       # the overlay's value
    menu._ui = wp.ScriptedUI({**_SETTINGS_ENTER, "settings.distance": "0.1",
                              "settings.effort": "7"})
    monkeypatch.setattr(enc, "CJXL_EFFORT", 9)
    menu.edit_settings()
    assert menu.config.config.default_distance == 0.1
    saved = json.loads(menu.config.config_path.read_text(encoding="utf-8"))
    assert sorted(saved["chosen_defaults"]) == ["default_distance", "default_effort"]
    again = wp.ConfigManager()
    assert again.config.default_distance == 0.1 and again.config.default_effort == 7
    # and the new "Archive TIFFs" job offers it on Enter
    m2 = wp.InteractiveMenu(again, wp.DependencyChecker(again))
    m2._ui = wp.ScriptedUI({"job.quality": None})
    wf = {"_task": "archive_tiff", "origin_format": "tiff", "dest_format": "jxl"}
    assert m2._job_quality(wf) is True
    assert wf["distance"] == 0.1


def test_chosen_default_control_an_old_config_is_not_chosen(tmp_path, monkeypatch):
    """Control (passes on the base too): an old config with 0.1 and no key
    still reads as "not chosen" (decision #26)."""
    path = tmp_path / HOSTILE / ".jxl_tools_config.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"default_distance": 0.1, "default_effort": 7}),
                    encoding="utf-8")
    monkeypatch.setattr(wp.ConfigManager, "_get_config_path", lambda self: path)
    cfg = wp.ConfigManager()
    assert cfg.config.default_distance is None and cfg.config.default_effort is None
    cfg.save_config()
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert "chosen_defaults" not in saved and "default_distance" not in saved


def test_chosen_default_a_name_without_a_value_goes(tmp_path, monkeypatch):
    path = tmp_path / HOSTILE / ".jxl_tools_config.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"default_quality": 95,
                                "chosen_defaults": ["default_quality", "default_effort",
                                                    "nonsense", 3]}), encoding="utf-8")
    monkeypatch.setattr(wp.ConfigManager, "_get_config_path", lambda self: path)
    cfg = wp.ConfigManager()
    assert cfg.config.default_quality == 95
    assert cfg.config.chosen_defaults == ["default_quality"]
    cfg.config.default_quality = None
    cfg.save_config()
    assert "chosen_defaults" not in json.loads(path.read_text(encoding="utf-8"))


# --- R5-S5: one constant for the lossy JPEG -> JXL distance ---------------------

def test_lossy_jpeg_distance_is_one_constant(menu, tmp_path, monkeypatch):
    monkeypatch.setattr(wp, "_LOSSY_JPEG_DISTANCE", 0.7)
    lib = _lib(tmp_path, "jpg [x]")
    wf = {"input_dir": str(lib), "origin_format": "jpeg", "dest_format": "jxl",
          "conversion_type": "convert_lossy", "mode": 1, "workers": 1,
          "_task": "reencode_jpeg", "advanced_options": {}, "extra_options": {},
          "mode_config": {}, "expert_flags": ""}
    menu._review_init(wf, STATUS)
    assert wf["distance"] == 0.7
    cmd = menu.build_child_cmd("t.py", "jpeg", "jxl", str(lib), None, 1, 1, wf,
                               wf["advanced_options"], manifest=False, quiet=True)
    flat = " ".join(map(str, cmd))
    assert "--distance 0.7" in flat, flat
    # the quality question offers it on Enter
    menu._ui = wp.ScriptedUI({"job.distance": None})
    wf2 = {"_task": "reencode_jpeg", "origin_format": "jpeg", "dest_format": "jxl"}
    assert menu._job_quality(wf2) is True
    assert wf2["distance"] == 0.7

"""The review's "Undated photos" row (round 130, #1130): --undated-other-scene
from the wizard. Shown only in a run that deletes, refuse until answered, kept
by "Repeat last job" and presets, never by the next new job, gone without a
delete; an old preset has no answer and refuses."""
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import jxl_photo as wp  # noqa: E402

STATUS = {k: True for k in
          ("cjxl", "djxl", "exiftool", "magick", "tifffile", "pillow", "imagecodecs")}
FLAG, LABEL = "--undated-other-scene", "Undated photos"


@pytest.fixture
def root(tmp_path):
    r = tmp_path / "lib" / "250118_吾妻山公園 [FINAL] x"
    (r / "_EXPORT" / "TIFF16").mkdir(parents=True)
    return r


@pytest.fixture
def menu(tmp_path, monkeypatch):
    monkeypatch.setattr(wp.ConfigManager, "_get_config_path",
                        lambda self: tmp_path / ".jxl_tools_config.json")
    monkeypatch.setattr(wp, "RICH_AVAILABLE", False)
    monkeypatch.setattr(wp.InteractiveMenu, "_confirm_archive_mode", lambda self: True)
    monkeypatch.setattr(wp.InteractiveMenu, "_confirm_in_place_replace", lambda self: True)
    cfg = wp.ConfigManager()
    return wp.InteractiveMenu(cfg, wp.DependencyChecker(cfg))


@pytest.fixture
def calls(monkeypatch):
    seen = []
    monkeypatch.setattr(wp.InteractiveMenu, "_stream_child",
                        lambda self, cmd, idle_timeout=3600: (seen.append(list(map(str, cmd))), 0)[1])
    return seen


def _job(menu, answers):
    menu._ui = wp.ScriptedUI(answers)
    menu.new_job_flow(STATUS)
    return menu._ui


def _shown(ui, label=LABEL):
    """The last drawn review row of that label, or None."""
    rows = [ln for ln in ui.output if label in ln and ln.strip()[:2].strip().isdigit()]
    return rows[-1] if rows else None


def _value(cmd, flag=FLAG):
    return cmd[cmd.index(flag) + 1] if flag in cmd else None


def _deleting(root, *actions, **more):
    return {"job.task": "1", "job.folder": str(root), "job.exclude": "-", "mode.pick": "D",
            "delete.continue": True, "delete.layout": "3", "delete.sure": True,
            "delete.skipped": False, "job.quality": "3", "review.action": list(actions), **more}


def _plain(root, *actions, **more):
    return {"job.task": "1", "job.folder": str(root), "job.exclude": "-", "mode.pick": "3",
            "job.quality": "3", "review.action": list(actions), **more}


def _replay(menu, session):
    menu._ui = wp.ScriptedUI({"session.folder": None, "session.overwrite": "2",
                              "session.dry_run": False, "session.proceed": True})
    menu._run_saved_session(session, STATUS)
    return menu._ui


def _row(menu, root):
    return _shown(_job(menu, _deleting(root, "q"))).split()[0]


def test_shown_only_where_it_matters(menu, calls, root):
    assert _shown(_job(menu, _plain(root, "q"))) is None
    line = _shown(_job(menu, _deleting(root, "q")))
    assert "an output that may be another photo's is refused: both files stay" in line
    # A delete typed in the expert flags counts like [D].
    ui = _job(menu, _plain(root, "x", "q", **{"review.expert": "--delete-source"}))
    assert _shown(ui) is not None


def test_nothing_is_sent_until_it_is_answered(menu, calls, root):
    _job(menu, _deleting(root, "r"))
    assert "--delete-source" in calls[-1] and FLAG not in calls[-1]
    assert menu.config.config.last_undated_other_scene is None


@pytest.mark.parametrize("key,word", [("1", "refuse"), ("2", "replace")])
def test_the_answer_reaches_the_script_the_preset_and_the_repeat(menu, calls, root, key, word,
                                                                  capsys):
    n = _row(menu, root)
    ui = _job(menu, _deleting(root, n, "s", "r", **{
        "review.undated": key, "review.preset_name": "P", "review.preset_overwrite": True}))
    assert _value(calls[-1]) == word
    assert ("WRITTEN OVER" in _shown(ui)) == (word == "replace")
    explained = [ln for ln in ui.output if "only when the two are proven" in ln]
    assert explained, ui.output[-30:]
    last = menu.config.session_snapshot()
    assert last["last_undated_other_scene"] == word
    capsys.readouterr()
    _replay(menu, last)
    assert _value(calls[-1]) == word
    panel = capsys.readouterr().out                 # "Last job" is printed
    assert "Delete source: ON" in panel, panel
    assert (f"{LABEL}: an output that may be another photo's is WRITTEN OVER" in panel) == (word == "replace")
    menu._run_saved_session(wp._preset_session(menu.config.config.presets["P"]), STATUS,
                            answers={"overwrite": False, "dry_run": False})
    assert _value(calls[-1]) == word
    # The next new job of the task starts from the script's own again.
    assert "refused" in _shown(_job(menu, _deleting(root, "r")))
    assert FLAG not in calls[-1]


def test_an_old_preset_refuses_and_a_sync_never_gets_it(menu, calls, root, capsys):
    n = _row(menu, root)
    _job(menu, _deleting(root, n, "r", **{"review.undated": "2"}))
    saved = menu.config.session_snapshot()
    old = {k: v for k, v in saved.items() if k != "last_undated_other_scene"}
    old["last_advanced_options"] = {k: v for k, v in old["last_advanced_options"].items()
                                    if k != "undated_other_scene"}
    _replay(menu, old)
    assert "--delete-source" in calls[-1] and FLAG not in calls[-1]
    # The same answers without the delete: nothing to say, nothing sent.
    sync = dict(saved, last_advanced_options={
        k: v for k, v in saved["last_advanced_options"].items() if k != "delete_source"})
    capsys.readouterr()
    _replay(menu, sync)
    assert "--delete-source" not in calls[-1] and FLAG not in calls[-1]
    assert LABEL not in capsys.readouterr().out


def test_a_word_typed_by_hand_in_the_file(menu, calls, root, capsys):
    """The config is a file people edit: a word the script does not know."""
    n = _row(menu, root)
    _job(menu, _deleting(root, n, "r", **{"review.undated": "2"}))
    saved = menu.config.session_snapshot()
    done = len(calls)
    _replay(menu, dict(saved, last_undated_other_scene="yes"))
    assert len(calls) == done
    capsys.readouterr()
    _replay(menu, dict(saved, last_undated_other_scene="Replace"))
    assert _value(calls[-1]) == "replace" and "WRITTEN OVER" in capsys.readouterr().out


def test_typed_in_the_expert_flags_the_row_says_so(menu, calls, root):
    ui = _job(menu, _deleting(root, "x", "r", **{"review.expert": f"{FLAG} replace"}))
    assert "WRITTEN OVER" in _shown(ui) and "(expert flags)" in _shown(ui)
    assert calls[-1].count(FLAG) == 1 and _value(calls[-1]) == "replace"


def test_the_script_s_own_setting_is_shown_and_can_be_refused(menu, calls, root, monkeypatch,
                                                              capsys):
    import jxl_tiff_encoder
    monkeypatch.setattr(jxl_tiff_encoder, "UNDATED_OTHER_SCENE", "replace")
    ui = _job(menu, _deleting(root, "q"))
    assert "WRITTEN OVER" in _shown(ui)
    _job(menu, _deleting(root, _shown(ui).split()[0], "r", **{"review.undated": "1"}))
    assert _value(calls[-1]) == "refuse"
    capsys.readouterr()
    _replay(menu, menu.config.session_snapshot())
    assert _value(calls[-1]) == "refuse" and "WRITTEN OVER" not in capsys.readouterr().out
    _job(menu, _deleting(root, "r"))                # not answered: the script's, and said
    capsys.readouterr()
    _replay(menu, menu.config.session_snapshot())
    assert FLAG not in calls[-1] and "WRITTEN OVER" in capsys.readouterr().out


def _cmd(menu, origin, dest, conv, **adv):
    wf = {"origin_format": origin, "dest_format": dest, "conversion_type": conv,
          "advanced_options": {"delete_source": True, "undated_other_scene": "replace", **adv}}
    return [str(c) for c in menu.build_child_cmd("x.py", origin, dest, "E:/in", None, 1, 2, wf,
                                                 wf["advanced_options"], manifest=True)]


def test_only_where_pictures_are_compared(menu):
    """Manifest rows too: never on the lossless route or on a JPEG of a JXL,
    never in a row whose delete was taken out."""
    for origin, dest, conv in (("tiff", "jxl", "jxl_tiff_encoder"),
                               ("jxl", "tiff", "jxl_tiff_decoder"),
                               ("jxl", "jxl", "jxl_recompress"),
                               ("jxl", "png", "jxl_to_png"),
                               ("jpeg", "jxl", "convert_lossy")):
        assert _value(_cmd(menu, origin, dest, conv)) == "replace", (origin, dest, conv)
        assert FLAG not in _cmd(menu, origin, dest, conv, delete_source=False)
    for origin, dest, conv in (("jpeg", "jxl", "transcode_lossless"),
                               ("jxl", "jpeg", "jxl_to_jpeg_lossless"),
                               ("jxl", "jpeg", "jxl_to_jpeg_force")):
        assert FLAG not in _cmd(menu, origin, dest, conv), (origin, dest, conv)

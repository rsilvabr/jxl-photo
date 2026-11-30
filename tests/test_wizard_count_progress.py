#!/usr/bin/env python3
"""R8c-S2 (2.31.1-dev13, the owner's call): the wizard says where the
transcoder's proof of A-058's recovered copies is while it plans.

With EXPORT_JPEG_FOLDER renamed (the settings overlay) and modes 6/7, the
transcoder's finder reads every JPEG of that folder whose output another
source also makes, and that source, whole (_drop_recovered_twins,
_is_recovered_copy). In a folder of recovered copies that is every copy:
minutes on a hard disk. The wizard's first count (_count_origin_files) and
its collision walk (_manifest_output_collisions) run that finder in process
with the child's logger off, so the run's progress lines never showed: a
silent screen. Now the child offers a hook (_TWIN_PROOF_PROGRESS) and the
wizard draws one line through its UI layer at most every
_PLAN_PROGRESS_TICK_S (_child_plan_progress) — and changes nothing of the
count, the collisions or the run's own log.

Pre-fix proof: f54ea54's jxl_photo.py, jxl_jpeg_transcoder.py and
jxl_photo_common.py extracted, this file run against them: the progress test
fails (no line, no hook), the others pass or fail on the missing names only.
"""

import os
import sys
import time
from contextlib import nullcontext
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import jxl_jpeg_transcoder as tr  # noqa: E402
import jxl_photo as wp  # noqa: E402

HOSTILE = "250118_吾妻山公園_菜の花 [FINAL] 100%off %d"
BACK = "JPEG_back 写真"
N_SAME, N_OTHER = 18, 6           # proven copies; same name, other photo


@pytest.fixture
def menu(tmp_path, monkeypatch):
    monkeypatch.setattr(wp.ConfigManager, "_get_config_path",
                        lambda self: tmp_path / ".jxl_tools_config.json")
    monkeypatch.setattr(wp, "RICH_AVAILABLE", False)
    monkeypatch.setattr(wp, "console", None)
    cfg = wp.ConfigManager()
    m = wp.InteractiveMenu(cfg, wp.DependencyChecker(cfg))
    m._ui = wp.ScriptedUI({})
    return m


@pytest.fixture
def library(tmp_path, monkeypatch):
    """24 colliding pairs below the marker: '<marker>/JPG [a]/x.jpg' and
    '<marker>/JPEG_back 写真/x.jpg' make the same JXL. 18 copies have their
    original's bytes (proven, left out), 6 are other photos (kept: they
    collide)."""
    monkeypatch.setattr(tr, "EXPORT_JPEG_FOLDER", BACK)
    monkeypatch.setattr(tr, "EXPORT_JPEG_SUBFOLDER", "")
    monkeypatch.setattr(tr, "_RECOVERED_TWIN_PROOFS", {})
    lib = tmp_path / HOSTILE / "01_Z7"
    jpg, back = lib / "_EXPORT" / "JPG [a]", lib / "_EXPORT" / BACK
    jpg.mkdir(parents=True)
    back.mkdir(parents=True)
    for i in range(N_SAME + N_OTHER):
        name = f"DSC {i:03d} (2) 写真.jpg"
        (jpg / name).write_bytes(b"\xff\xd8" + bytes([i]) * 300)
        other = i if i < N_SAME else i + 100
        (back / name).write_bytes(b"\xff\xd8" + bytes([other]) * 300)
    return lib


def _wf(lib):
    return {"origin_format": "jpeg", "dest_format": "jxl",
            "conversion_type": "transcode_lossless", "input_dir": str(lib),
            "mode_config": {}}


def _plan(menu, lib):
    """(the count, the collisions as names), each proof made again."""
    tr._RECOVERED_TWIN_PROOFS.clear()
    n = menu._count_origin_files(_wf(lib), 6)
    tr._RECOVERED_TWIN_PROOFS.clear()
    wf = _wf(lib)
    col = menu._manifest_output_collisions(
        [(str(lib), str(lib), 6)], {".jpg", ".jpeg"}, origin="jpeg", dest="jxl",
        export_marker="_EXPORT", row_effs=[(wf, {})], cross_sink={},
        conversion_type="transcode_lossless")
    return n, sorted((os.path.normcase(str(a)), os.path.normcase(str(b)),
                      os.path.normcase(str(c))) for a, b, c in col)


class _Clock:
    """time for jxl_photo with a monotonic that moves 1 s per call."""

    def __init__(self):
        self.t = 1000.0

    def monotonic(self):
        self.t += 1.0
        return self.t

    def __getattr__(self, name):
        return getattr(time, name)


def _progress_lines(menu):
    return [ln for ln in menu.ui.output if "name collision" in ln]


def test_the_plan_shows_the_proof_and_counts_the_same(menu, library, monkeypatch):
    # The plan without the progress: the same functions, the hook never set.
    with monkeypatch.context() as m:
        m.setattr(wp, "_child_plan_progress", lambda child, ui: nullcontext(),
                  raising=False)
        before = _plan(menu, library)
    assert _progress_lines(menu) == []
    menu.ui.output.clear()
    # 24 sources + the 6 unproven copies; the 6 collide.
    assert before[0] == N_SAME + 2 * N_OTHER
    assert len(before[1]) == N_OTHER

    monkeypatch.setattr(wp, "time", _Clock())
    after = _plan(menu, library)
    assert after == before                        # count and collisions identical
    lines = _progress_lines(menu)
    n = N_SAME + N_OTHER
    # Both plans (the count, then the walk) said where they were: every 3 s
    # of the fake clock (one call = 1 s), and a last line at the end.
    for _plan_lines in (lines[:len(lines) // 2], lines[len(lines) // 2:]):
        assert f"3/{n}, about" in " ".join(_plan_lines), lines
        assert _plan_lines[-1].endswith("done in " + wp._short_duration(n)), lines
    assert all(f"'{BACK.lower()}'" in ln and "JPEG files" in ln for ln in lines), lines
    assert getattr(tr, "_TWIN_PROOF_PROGRESS", None) is None   # put back after each plan


def test_a_short_proof_prints_nothing(menu, library):
    """The real clock: 24 tiny pairs take milliseconds, under the tick — the
    screens of every other plan are unchanged."""
    _plan(menu, library)
    assert _progress_lines(menu) == []


def test_a_run_has_no_hook_and_a_failing_hook_changes_nothing(library, monkeypatch):
    """The run (no wizard) calls nothing; a hook that raises never changes
    which files the finder keeps."""
    import types
    monkeypatch.setattr(tr, "logger", types.SimpleNamespace(
        info=lambda *a, **k: None, warning=lambda *a, **k: None,
        debug=lambda *a, **k: None, error=lambda *a, **k: None, handlers=[object()]))
    args = types.SimpleNamespace(mode=6, export_jpeg_folder=None, export_subfolder=None,
                                 output_name=None)
    assert getattr(tr, "_TWIN_PROOF_PROGRESS", None) is None
    plain = sorted(map(str, tr.find_jpegs_recursive(library, args)))

    calls = []

    def boom(kind, folder, i, n):
        calls.append(i)
        raise RuntimeError("a UI that fails")

    tr._RECOVERED_TWIN_PROOFS.clear()
    monkeypatch.setattr(tr, "_TWIN_PROOF_PROGRESS", boom, raising=False)
    assert sorted(map(str, tr.find_jpegs_recursive(library, args))) == plain
    assert calls == list(range(0, N_SAME + N_OTHER + 1))

"""R9 of the 2026-11-30 audit fixes: the `setup` (A-080, A-102, A-103, A-153).
Every run is on the JSON store of JXLPHOTO_SETUP_PATH_STORE and a throwaway
LOCALAPPDATA (the `env` fixture of test_setup_tools.py): no test touches the
registry, the real PATH or the real wizard config. Folders carry Japanese,
[ ], a space and `100%off %d`.
"""
import json
import sys

import pytest

import jxl_photo as wp
# The fixtures and helpers of the setup's own tests (autouse included).
from test_setup_tools import (  # noqa: F401
    _fake_tools_are_startable, all_tools, env, fake_probe, py_ok, tool, libjxl,
    RecordingUI)

pytestmark = pytest.mark.skipif(sys.platform != "win32",
                                reason="the setup's PATH model is Windows'")


def test_fix_all_looks_again_after_a_write(env):
    """A-080. Two exiftool copies: `old` (12.00) comes first and wins, `b`
    (the tested version) is the CONFLICT whose fix removes b. The first
    suggested fix (the OLD one: a folder to point at) is answered with b
    itself: b is the winner from then on, and the old report still said it
    was not — the second question offered to take the winner out of the
    PATH."""
    a, b, c = all_tools(env.root)
    old = env.root / "old exiftool"
    tool(old, "exiftool", "12.00")
    env.set_path(user=[old, a, b, c])
    report = wp._diagnose(env.store, fake_probe, "")
    todo = [f for f in report.findings if f.fix and f.severity in ("error", "warning")]
    assert [f.code for f in todo] == ["OLD", "CONFLICT"], report.findings
    ui = wp.ScriptedUI({"setup.unit": ["p"], "setup.folder": [str(b)],
                        "setup.confirm": [True] * 4, "setup.remove_old": [True] * 2})
    wp._setup_fix_all(ui, env.store, wp._setup_default_args(), report, todo,
                      probe=fake_probe, process_path="")
    entries = wp._path_entries(env.store.read("user")[0])
    assert str(b) in entries, ("the winner left the PATH", entries)
    assert "changed: the rest of the suggestions are from a new check" in " | ".join(ui.output)
    after = wp._diagnose(env.store, fake_probe, "")
    assert after.units["exiftool"].winners, after.units["exiftool"]


def test_a_failed_write_leaves_no_backup_and_z_still_undoes_the_real_change(env, monkeypatch):
    """A-102."""
    env.set_path(user=r"C:\a")
    assert wp._write_path(env.store, "user", r"C:\new;C:\a", expected_before=r"C:\a",
                          expected_type=2, reason="real", say=lambda s: None)
    (real,) = env.backups.glob("*_user*.json")

    def refuse(scope, value, regtype):
        raise OSError("access denied")
    env.store.write = refuse                # an instance attribute: `del` puts it back
    said = []
    now = env.store.read("user")
    assert not wp._write_path(env.store, "user", r"C:\newer;C:\new;C:\a", expected_before=now[0],
                              expected_type=now[1], reason="fails", say=said.append)
    assert any("failed" in s for s in said), said
    assert list(env.backups.glob("*_user*.json")) == [real]          # the failed one is gone
    del env.store.write
    ui = RecordingUI({"setup.undo": None})
    assert wp._undo_last_change(env.store, ui)
    assert env.store.read("user")[0] == r"C:\a"                       # the REAL change undone


def test_the_system_plans_failed_write_leaves_no_backup_either(env, monkeypatch):
    env.set_path(system=r"C:\Windows")
    plan, sha = wp._write_system_plan(r"C:\x;C:\Windows", r"C:\Windows", 2, "t")

    def refuse(scope, value, regtype):
        raise OSError("access denied")
    env.store.write = refuse
    assert wp._apply_system_path_plan(env.store, plan, sha) == 5
    assert not list(env.backups.glob("*_system*.json"))


def test_a_semicolon_inside_quotes_belongs_to_its_entry():
    """A-103."""
    value = r'"C:\Tools;x\bin";C:\Windows;"C:\Program Files\a b"'
    assert wp._path_entries(value) == [r'"C:\Tools;x\bin"', r"C:\Windows",
                                       r'"C:\Program Files\a b"']
    # a removal leaves the others byte for byte
    assert wp._path_edit(value, remove=[r"C:\Windows"]) == \
        r'"C:\Tools;x\bin";"C:\Program Files\a b"'
    assert wp._path_entries(r"C:\a;;C:\b ; ") == [r"C:\a", r"C:\b"]      # control


def test_an_entry_with_an_odd_quote_gets_no_fix(env):
    a, b, c = all_tools(env.root)
    odd = '"' + str(env.root / "gone 写真 [x]")
    env.set_path(user=[a, b, c, odd])
    found = [f for f in wp._diagnose(env.store, fake_probe, "").findings
             if f.code == "STALE_ENTRY"]
    assert found and all(f.fix is None for f in found), found
    assert "quote without its pair" in found[0].message


def test_control_a_plain_stale_entry_keeps_its_fix(env):
    a, b, c = all_tools(env.root)
    env.set_path(user=[a, b, c, str(env.root / "gone 写真 [x]")])
    found = [f for f in wp._diagnose(env.store, fake_probe, "").findings
             if f.code == "STALE_ENTRY"]
    assert found and found[0].fix and found[0].fix[0] == "remove_entries"


@pytest.mark.parametrize("scope", ["user", "system"])
def test_an_empty_value_is_refused_the_same_way_in_both_scopes(env, scope):
    """A-153."""
    env.set_path(**{scope: r"C:\only"})
    said = []
    ok = wp._write_path(env.store, scope, "", expected_before=r"C:\only", expected_type=2,
                        reason="t", say=said.append)
    assert not ok and "would be empty" in said[0], said
    assert env.store.read(scope) == (r"C:\only", 2)
    assert not list(env.backups.glob("*.json")) if env.backups.exists() else True


def test_the_elevated_side_says_empty_not_unreadable(env):
    env.set_path(system=r"C:\only")
    plan, sha = wp._write_system_plan("", r"C:\only", 2, "t")
    assert wp._apply_system_path_plan(env.store, plan, sha) == 4
    assert "empty" in wp._plan_result(plan)["message"]
    assert env.store.read("system") == (r"C:\only", 2)

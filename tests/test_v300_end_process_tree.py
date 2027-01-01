#!/usr/bin/env python3
"""3.0.0-dev7 (L1, item 5): the wizard ends a script and all that it started by handles
(_end_process_tree). `taskkill /T` went by process numbers, and Windows gives the number
of a process that ended to the next one: a Ctrl+C pressed twice could end a stranger's
program. The tests' own kills go the same way (_script_host.end_tree).

A number given again cannot be made to order, so the tests lie to the function about
WHO is there (a stranger said to be a child, a child said to be older than its parent),
as Windows' list would after such a change, and look at who is ended.
"""
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

import jxl_photo as wizard
import jxl_photo_common as common

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows' process numbers")
SLEEP = "import time; time.sleep(120)"
# Starts the next one, says its number (each in a file of its own: two that append to one at
# the same moment write over each other), and sleeps.
CHAIN = """
import subprocess, sys, time
n, f = int(sys.argv[1]), sys.argv[2]
if n:
    p = [subprocess.Popen([sys.executable, "-c", sys.argv[3], str(n - 1), f, sys.argv[3]]) for _ in range(2)]
i = __import__('os').getpid()
open(f"{f}.{i}", "w").write(str(i))
time.sleep(120)
"""


@pytest.fixture
def started():
    """Popen, and an end for whatever is left of them, each by its own handle."""
    left = []

    def start(*args):
        p = subprocess.Popen([sys.executable, "-c", *args], stdin=subprocess.DEVNULL)
        left.append(p)
        return p
    yield start
    for p in left:
        p.kill()
        p.wait(30)


@pytest.fixture
def look():
    return common._Processes()


def numbers(f, n):
    end = time.monotonic() + 60
    while time.monotonic() < end:
        got = [x for p in f.parent.glob(f.name + "*") for x in p.read_text().split()]
        if len(got) >= n:
            return [int(x) for x in got]
        time.sleep(0.05)
    raise AssertionError(f"only {got} began")


@pytest.mark.parametrize("order", ["as Windows tells", "the last ones first"])
def test_the_whole_tree_ends_and_nobody_else(started, look, tmp_path, monkeypatch, order):
    """Seven processes in three generations; a stranger and this process live on.
    Windows may name a grandchild before its parent."""
    if order == "the last ones first":
        everybody = common._Processes.everybody
        monkeypatch.setattr(common._Processes, "everybody", lambda self: everybody(self)[::-1])
    stranger = started(SLEEP)
    root = started(CHAIN, "2", str(tmp_path / "pids"), CHAIN)
    held = [look.hold(n) for n in numbers(tmp_path / "pids", 7)]
    assert all(held) and not any(look.ended(h) for h in held)
    began = time.monotonic()
    wizard._kill_process_tree(root)
    assert all(look.ended(h) for h in held), "it came back before they had ended"
    assert root.wait(5) == 1 and stranger.poll() is None and time.monotonic() - began < 5
    for h in held:
        look.let_go(h)


def test_a_child_of_a_script_that_ended_by_itself(started, look, tmp_path):
    """The Popen still holds its number, so what names it as parent is its child."""
    f = tmp_path / "pids"
    root = started("import subprocess, sys; p = subprocess.Popen([sys.executable, '-c', sys.argv[1]]); "
                   "open(sys.argv[2], 'w').write(str(p.pid))", SLEEP, str(f))
    assert root.wait(60) == 0
    child = look.hold(numbers(f, 1)[0])
    wizard._kill_process_tree(root)
    assert look.ended(child, 5) and root.returncode == 0
    look.let_go(child)


def test_a_stranger_with_a_childs_number(started, monkeypatch):
    """Between the list and the look the child ended, and its number went to another
    program: that one, asked itself, names another parent."""
    stranger, root = started(SLEEP), started(SLEEP)
    everybody = common._Processes.everybody
    monkeypatch.setattr(common._Processes, "everybody",
                        lambda self: [*everybody(self), (stranger.pid, root.pid)])
    common._end_process_tree(root)
    assert root.wait(30) == 1 and stranger.poll() is None


def test_a_program_older_than_its_parent(started, monkeypatch):
    """Its real parent ended long ago, and that number is our script's today: it names
    it as parent too, but it began before it."""
    stranger, root = started(SLEEP), started(SLEEP)
    everybody, parent = common._Processes.everybody, common._Processes.parent
    asked = []
    monkeypatch.setattr(common._Processes, "everybody",
                        lambda self: [*everybody(self), (stranger.pid, root.pid)])

    def says(self, handle):
        asked.append(parent(self, handle))
        return root.pid
    monkeypatch.setattr(common._Processes, "parent", says)
    common._end_process_tree(root)
    assert asked and root.wait(30) == 1 and stranger.poll() is None


def test_when_windows_says_nothing_the_script_still_ends(started, monkeypatch):
    root = started(SLEEP)
    monkeypatch.setattr(common._Processes, "began", lambda *a: (_ for _ in ()).throw(OSError("no")))
    wizard._kill_process_tree(root)
    assert root.wait(30) == 1


def test_a_stand_in_is_only_asked_to_end():
    class Stand:
        pid, killed = os.getpid(), 0

        def kill(self):
            self.killed += 1
    s = Stand()
    wizard._kill_process_tree(s)
    assert s.killed == 1


def test_nothing_in_the_repository_ends_a_program_by_its_number():
    repo = Path(__file__).resolve().parent.parent
    files = [f for d in (".", "tests", "tools") for f in (repo / d).glob("*.py")
             if f.name not in (Path(__file__).name, "jxl_jpeg_transcoder_HDR.py")]
    assert len(files) > 200
    # A line that says "of this test" ends a script the test has just found by its own folder.
    bad = [f.name for f in files if any(re.search(r"""["']taskkill["']|os\.kill\((?!os\.getpid)""", x)
                                        and "of this test" not in x
                                        for x in f.read_text(encoding="utf-8", errors="replace").splitlines())]
    assert not bad, bad

"""The ready process (_script_host.py) gives what a process of its own gives.

Small programs under a script's name, run both ways by the same call: exit
code, streams, arguments, environment, folder, what is left behind. The real
scripts run both ways too: `JXLPHOTO_TESTS_OWN_PROCESS=1` runs the whole suite
without it."""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

import _script_host
import conftest
from _kept_bytecode import keep

REPO = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(os.name != "nt", reason="the ready process is for Windows")
HOSTILE = "写真 [v1] 100%off (2)"


def _script(tmp_path, body, name="jxl_tiff_encoder.py"):
    folder = tmp_path / HOSTILE
    folder.mkdir(exist_ok=True)
    path = folder / name
    path.write_text(body, encoding="utf-8")
    return path


def _env(**more):
    return {**os.environ, "PYTHONIOENCODING": "utf-8", **more}


def _both(cmd, **kwargs):
    """The same call by a process of its own and by the ready one."""
    kwargs.setdefault("env", _env())
    assert _script_host.takes(cmd, kwargs), "this call would never reach the ready process"
    own = conftest._plain_run(cmd, **kwargs)
    ready = _script_host.run(cmd, kwargs)
    assert ready is not None
    assert (ready.returncode, ready.stdout, ready.stderr) == \
        (own.returncode, own.stdout, own.stderr)
    return ready


def test_the_suite_s_calls_reach_it(tmp_path, monkeypatch):
    seen = []
    real = _script_host.run
    monkeypatch.setattr(_script_host, "run", lambda a, k: seen.append(a) or real(a, k))
    monkeypatch.setattr(conftest, "_own_process", False)
    s = _script(tmp_path, "print('here')")
    r = subprocess.run([sys.executable, str(s)], capture_output=True, text=True)
    assert r.stdout == "here\n" and len(seen) == 1
    monkeypatch.setattr(conftest, "_own_process", True)
    subprocess.run([sys.executable, str(s)], capture_output=True, text=True)
    assert len(seen) == 1


@pytest.mark.own_process
def test_the_marker_gives_a_process_of_its_own():
    assert conftest._own_process is True


@pytest.mark.parametrize("end,code", [
    ("", 0), ("sys.exit()", 0), ("sys.exit(3)", 3), ("sys.exit(130)", 130),
    ("sys.exit('words')", 1), ("raise ValueError('写真')", 1), ("sys.exit(-1)", 0xFFFFFFFF)])
def test_exit_codes_and_streams(tmp_path, end, code):
    s = _script(tmp_path, "import sys\nprint('out 写真')\nprint('err ✓', file=sys.stderr)\n" + end)
    r = _both([sys.executable, str(s)], capture_output=True)
    assert r.returncode == code and r.stdout == "out 写真\r\n".encode()
    assert _both([sys.executable, str(s)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                 text=True, encoding="utf-8").stderr is None


def test_arguments_environment_folder_and_closed_stdin(tmp_path):
    s = _script(tmp_path, "import os, sys\nprint(sys.argv, os.getcwd(), os.environ['TSP_X'])\n"
                          "print(__name__, __file__, sys.path[0], repr(sys.stdin.read()))\n"
                          "print(sys.stdout.encoding, sys.stdout.isatty(), sys.stderr.errors)\n")
    r = _both([sys.executable, str(s), "a b", "[1] 写真", "--x=%d"], capture_output=True,
              text=True, encoding="utf-8", cwd=str(tmp_path), env=_env(TSP_X="é 写"),
              stdin=subprocess.DEVNULL)
    assert "[1] 写真" in r.stdout and "é 写" in r.stdout and "__main__" in r.stdout


def test_the_tools_a_script_starts_write_into_its_output(tmp_path):
    s = _script(tmp_path, "import subprocess, sys\n"
                          "print('first', flush=True)\n"
                          "subprocess.run([sys.executable, '-c', 'print(\"child\")'])\n")
    assert _both([sys.executable, str(s)], capture_output=True).stdout == b"first\r\nchild\r\n"


def test_nothing_of_a_run_is_left_for_the_next(tmp_path):
    body = ("import atexit, builtins, logging, os, sys\n"
            "import jxl_photo_common as c\n"
            "print(c.STATE, len(logging.getLogger().handlers), 'LEFT' in os.environ,\n"
            "      'left' in sys.path, logging.getLogger('jxl').handlers)\n"
            "c.STATE.append(1); os.environ['LEFT'] = '1'; sys.path.append('left')\n"
            "logging.basicConfig(); logging.getLogger('jxl').addHandler(logging.NullHandler())\n"
            "atexit.register(print, 'the end')\n")
    s = _script(tmp_path, body)
    _script(tmp_path, "STATE = []\n", "jxl_photo_common.py")
    cmd = [sys.executable, str(s)]
    first = _both(cmd, capture_output=True, text=True)
    assert first.stdout == "[] 0 False False []\nthe end\n", first.stderr
    assert _both(cmd, capture_output=True, text=True).stdout == first.stdout


def test_a_changed_script_never_runs_as_its_old_self(tmp_path):
    """Same size, same second: Python's own bytecode check would miss it."""
    s = _script(tmp_path, "import jxl_photo_common as c\nprint('A', c.X)\n")
    common = _script(tmp_path, "X = 1\n", "jxl_photo_common.py")
    # as the suite runs them: a script that keeps its own bytecode asks Python alone
    cmd, kw = [sys.executable, str(s)], dict(capture_output=True, text=True,
                                             env=_env(PYTHONDONTWRITEBYTECODE="1"))
    assert _script_host.run(cmd, kw).stdout == "A 1\n"
    st = [os.stat(p) for p in (s, common)]
    s.write_text("import jxl_photo_common as c\nprint('B', c.X)\n", encoding="utf-8")
    common.write_text("X = 2\n", encoding="utf-8")
    for p, was in zip((s, common), st):
        os.utime(p, ns=(was.st_atime_ns, was.st_mtime_ns))
    assert _script_host.run(cmd, kw).stdout == "B 2\n"


def test_the_kept_bytecode_is_checked_by_content(tmp_path):
    s = _script(tmp_path, "X = 1\n", "some_module.py")
    was = os.stat(s)
    keep(s)
    ask = [sys.executable, "-c", "import some_module; print(some_module.X)"]
    run = dict(capture_output=True, text=True, cwd=str(s.parent))
    assert subprocess.run(ask, **run).stdout == "1\n"
    s.write_text("X = 2\n", encoding="utf-8")
    os.utime(s, ns=(was.st_atime_ns, was.st_mtime_ns))
    assert subprocess.run(ask, **run).stdout == "2\n"


def test_a_time_out_ends_it_and_the_next_run_is_whole(tmp_path):
    s = _script(tmp_path, "import sys, time\nif len(sys.argv) > 1: time.sleep(60)\nprint('ok')\n")
    kw = dict(capture_output=True, text=True, env=_env())
    assert _script_host.run([sys.executable, str(s)], kw).stdout == "ok\n"
    t = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        _script_host.run([sys.executable, str(s), "wait"], {**kw, "timeout": 0.5})
    assert time.monotonic() - t < 30
    assert _script_host.run([sys.executable, str(s)], kw).stdout == "ok\n"


def test_a_script_that_ends_its_process_is_answered_as_it_ended(tmp_path):
    s = _script(tmp_path, "import os\nprint('last', flush=True)\nos._exit(7)\n")
    r = _both([sys.executable, str(s)], capture_output=True, text=True)
    assert (r.returncode, r.stdout) == (7, "last\n")


@pytest.mark.parametrize("args,kwargs", [
    (["{s}", "--serve"], {"capture_output": True}),
    (["-c", "pass"], {"capture_output": True}),
    (["{s}"], {}),
    (["{s}"], {"capture_output": True, "input": b"y\n"}),
    (["{s}"], {"capture_output": True, "creationflags": 0x08000000}),
    (["{s}"], {"capture_output": True, "env": {"PATH": "x"}}),
    (["{s}"], {"capture_output": True, "env": "pythonpath"})])
def test_what_it_leaves_to_a_process_of_its_own(tmp_path, args, kwargs):
    s = str(_script(tmp_path, "print(1)"))
    if kwargs.get("env") == "pythonpath":
        kwargs = {**kwargs, "env": {**os.environ, "PYTHONPATH": "x"}}
    assert not _script_host.takes([sys.executable] + [a.format(s=s) for a in args], kwargs)
    assert not _script_host.takes([sys.executable, str(REPO / "jxl_photo.py"), "setup"],
                                  {"capture_output": True})


@pytest.mark.skipif(not all(shutil.which(t) for t in ("cjxl", "djxl", "exiftool")),
                    reason="needs cjxl, djxl and exiftool on PATH")
def test_the_real_scripts_say_and_write_the_same(tmp_path):
    """Encode, decode, recompress, a second run and a refusal: what each says
    (but its times and its log's name) and the files it leaves."""
    import re
    import numpy as np
    import tifffile
    y, x = np.mgrid[0:48, 0:64]
    a = np.stack([x * 900, y * 1200, (x + y) * 500], -1).astype(np.uint16)
    said = {}
    for way in ("own", "ready"):
        root = tmp_path / HOSTILE       # the same folder both times
        shutil.rmtree(root, ignore_errors=True)
        (root / "in").mkdir(parents=True)
        tifffile.imwrite(str(root / "in" / "写真 [1].tif"), a, photometric="rgb",
                         metadata=None, datetime="2020:01:01 00:00:00")
        os.utime(root / "in" / "写真 [1].tif", (1.6e9, 1.6e9))
        said[way] = []
        for args in (["jxl_tiff_encoder.py", root / "in", root / "jxl", "--mode", "0",
                      "--effort", "1", "--workers", "1"],
                     ["jxl_tiff_encoder.py", root / "in", root / "jxl", "--mode", "0",
                      "--effort", "1", "--workers", "1"],
                     ["jxl_tiff_decoder.py", root / "jxl", root / "back", "--mode", "0",
                      "--workers", "1"],
                     ["jxl_recompressor.py", root / "jxl", root / "small", "--mode", "0",
                      "--distance", "2", "--effort", "1", "--workers", "1"],
                     ["jxl_jpeg_transcoder.py", root / "jxl", "--mode", "0", "--nothing"],
                     ["jxl_photo.py", "--version"]):
            cmd = [sys.executable, str(REPO / args[0]), *map(str, args[1:])]
            kw = dict(capture_output=True, text=True, encoding="utf-8", errors="replace",
                      env=_env(COLUMNS="300"), stdin=subprocess.DEVNULL)
            assert _script_host.takes(cmd, kw)
            r = conftest._plain_run(cmd, **kw) if way == "own" else _script_host.run(cmd, kw)
            text = re.sub(r"[0-9a-f]{32}|\d{8}_\d{6}_\d+\.log|\d\d:\d\d:\d\d|[\d.]+ ?(GB|MB|KB|s|ms)\b|\((physical|commit)\)|"
                          r"[\d.]+x\b", "#", r.stdout + r.stderr)
            said[way].append((args[0], r.returncode, text))
        said[way].append(sorted((str(p.relative_to(root)), p.stat().st_size)
                                for p in root.rglob("*") if p.is_file()))
    for own, ready in zip(said["own"], said["ready"]):
        if own != ready and isinstance(own[-1], str):
            import difflib
            pytest.fail("\n".join(difflib.unified_diff(own[-1].splitlines(),
                                                       ready[-1].splitlines(), "own", "ready")))
        assert own == ready
    assert [c for _, c, _ in said["own"][:-1]] == [0, 0, 0, 0, 2, 0], said["own"]
    assert len(said["own"][-1]) == 4, said["own"][-1]

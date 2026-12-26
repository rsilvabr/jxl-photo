"""Stop, heard by a script that has hardly started (gui/stopping.py, gui/site)."""
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from gui import paths, stopping  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != "nt", reason="a named event of Windows")


@pytest.mark.parametrize("wait", [0, 0.02, 0.05, 0.1, 0.3])
def test_a_stop_in_the_first_moment_is_not_lost(tmp_path, wait):
    f = tmp_path / "script.py"
    f.write_text("import sys, time\ntry:\n    for _ in range(400):\n        time.sleep(0.01)\nexcept KeyboardInterrupt:\n    sys.exit(7)\nsys.exit(3)\n", "utf-8")
    s = stopping.Stop()
    env = {**paths.toolkit_env(tmp_path), stopping.NAME: s.name}
    try:
        for _ in range(3):
            p = subprocess.Popen([sys.executable, str(f)], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            time.sleep(wait)
            s.set()
            out = p.communicate(timeout=60)[0]
            assert p.returncode not in (0, 3), out             # (as the first lines run, a signal ends it by itself: that is a stop, too)
            s.close()
            s = stopping.Stop()
            env[stopping.NAME] = s.name
    finally:
        s.close()

"""A process that is ready before the script is asked for (2026-12-23).

The suite runs the five scripts some thousands of times as programs. Most of
each run was not the script: Python starting, numpy and tifffile being read,
10 000 to 18 000 lines being compiled. This process has done that once. For
each job it then does what a new process would do: the script's source is read
from the disk (and compiled again when its bytes changed), it and
jxl_photo_common are executed as NEW modules under `__main__`, with the job's
own arguments, environment, current folder, stdin, stdout and stderr (at the
level of the file descriptors, so the tools the script starts have them too),
and at the end its threads are joined, its atexit functions run, its log files
closed and its signal handlers taken back.

One thing is kept from job to job, the one the scripts' own serve mode keeps:
the ExifTool processes left idle and the answer to `exiftool -ver`
(_EXIFTOOL_POOL, _EXIFTOOL_BATCH) -- for the same common module, the same
folder, the same ExifTool. An ExifTool costs as much to start as the script.

What it cannot show is a fault of the start itself (a package that is missing,
a module nobody imports). `JXLPHOTO_TESTS_OWN_PROCESS=1` runs every script in
a process of its own, as before: the run before a release. A test that is
ABOUT the process takes `@pytest.mark.own_process`.

This file is both ends: `run()` is what conftest puts in the place of
subprocess.run for the scripts, `python _script_host.py` is the process.
"""
import json
import locale
import os
import shutil
import subprocess
import sys
import tempfile
import threading

SCRIPTS = ("jxl_tiff_encoder.py", "jxl_tiff_decoder.py", "jxl_recompressor.py",
           "jxl_jpeg_transcoder.py", "jxl_photo.py")
# The environment an ExifTool that is kept was started with: its settings file,
# its clock, its temp folder.
_EXIFTOOL_READS = ("EXIFTOOL_HOME", "HOME", "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "TZ",
                   "LANG", "LC_ALL", "TEMP", "TMP", "PERL5LIB", "PERL5OPT")
JOBS_PER_HOST = 60          # then a new one: nothing can pile up for long


# ------------------------------------------------------------- the process
def _host_main():
    import ast
    import atexit
    import gc
    import hashlib
    import importlib.util
    import logging
    import marshal
    import signal
    import time
    import traceback

    # What every script imports: read once.
    import concurrent.futures.thread    # noqa: F401
    import numpy                    # noqa: F401
    import tifffile                 # noqa: F401
    from PIL import Image

    jobs_in = os.fdopen(os.dup(0), "r", encoding="utf-8")
    jobs_out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    nul = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(nul, fd)

    plain_parse, trees = ast.parse, {}

    def parse_once(source, *args, **kwargs):
        if args or kwargs or not isinstance(source, str) or len(source) < 50_000:
            return plain_parse(source, *args, **kwargs)
        if source not in trees:
            if len(trees) > 8:
                trees.clear()
            trees[source] = plain_parse(source)
        return trees[source]

    ast.parse = parse_once
    codes = {}
    modules_before = set(sys.modules)
    path_before = list(sys.path)
    signals_before = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGBREAK)}
    loggers_before = set(logging.Logger.manager.loggerDict)
    max_pixels = Image.MAX_IMAGE_PIXELS
    plain_register, plain_unregister = atexit.register, atexit.unregister
    own = os.path.dirname(os.path.abspath(__file__))
    inside = tuple(os.path.normcase(p) for p in {sys.prefix, sys.base_prefix})
    gc.collect()
    gc.freeze()

    def code_of(path):
        """The script's code: conftest's bytecode when its hash is the
        source's (PEP 552), else compiled here, once per content."""
        with open(path, "rb") as f:
            data = f.read()
        key = (path, hashlib.sha256(data).digest())
        if key not in codes:
            head = importlib.util.MAGIC_NUMBER + b"\x03\0\0\0" + importlib.util.source_hash(data)
            try:
                with open(importlib.util.cache_from_source(path), "rb") as f:
                    kept = f.read()
            except (OSError, ValueError):
                kept = b""
            codes[key] = kept[16:] if kept[:16] == head else marshal.dumps(
                compile(data, path, "exec", dont_inherit=True))
        return marshal.loads(codes[key])

    def streams(env):
        enc, _, errors = env.get("PYTHONIOENCODING", "").partition(":")
        enc = enc or locale.getpreferredencoding(False)
        sys.stdin = open(0, "r", encoding=enc, errors=errors or "strict", closefd=False)
        sys.stdout = open(1, "w", encoding=enc, errors=errors or "strict", closefd=False)
        sys.stderr = open(2, "w", encoding=enc, errors="backslashreplace", closefd=False,
                          buffering=1)
        sys.__stdin__, sys.__stdout__, sys.__stderr__ = sys.stdin, sys.stdout, sys.stderr

    kept = {}           # the ExifTools of the last job, and for whom they are good

    def keep_exiftool(common, mine):
        """Hand this job the idle ExifTools of the one before, at the first
        line of the script's `__main__` (after its imports, before main())."""
        plain = common._ctrl_c_stops_children

        def before_main(G):
            plain(G)
            mine["G"] = G
            if kept.get("for") == mine["for"]:
                G._EXIFTOOL_BATCH.update(kept["facts"])
                pool = G._EXIFTOOL_POOL
                pool.idle.extend(kept["idle"])
                pool.live.extend(kept["idle"])
                if kept["idle"] and not pool._at_exit:
                    atexit.register(pool.close_all)
                    pool._at_exit = True
                kept.clear()

        common._ctrl_c_stops_children = before_main

    def leave_exiftool(common, mine, cwd):
        """Before the atexit functions close them: the idle ones stay."""
        G = mine.get("G")
        if G is None:
            return
        pool, facts = G._EXIFTOOL_POOL, dict(G._EXIFTOOL_BATCH)
        with pool.lock:
            idle = [s for s in pool.idle if s.alive() and s.cwd == cwd]
            if pool.busy or not idle or common._exiftool_below_minimum(G):
                return
            pool.idle = [s for s in pool.idle if s not in idle]
            pool.live = [s for s in pool.live if s not in idle]
        for old in kept.pop("idle", ()):
            old.close()
        kept.update({"for": mine["for"], "idle": idle, "facts": facts})

    def one(job):
        env = job["env"]
        os.environ.clear()
        os.environ.update(env)
        os.chdir(job["cwd"])
        cwd = os.getcwd()
        fd_in = os.open(os.devnull, os.O_RDONLY)
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_BINARY
        fd_out = os.open(job["out"], flags)
        fd_err = fd_out if job["err"] == job["out"] else os.open(job["err"], flags)
        for fd, n in ((fd_in, 0), (fd_out, 1), (fd_err, 2)):
            os.dup2(fd, n)
        for fd in {fd_in, fd_out, fd_err}:
            os.close(fd)
        streams(env)
        tempfile.tempdir = None
        script = job["argv"][0]
        sys.argv = list(job["argv"])
        sys.orig_argv = [sys.executable, *job["argv"]]
        sys.path[:] = [os.path.dirname(os.path.abspath(script)), *path_before[1:]]
        sys.path_importer_cache.pop(sys.path[0], None)
        importlib.invalidate_caches()
        sys.dont_write_bytecode = bool(env.get("PYTHONDONTWRITEBYTECODE"))
        exits = []

        def register(fn, *a, **k):
            exits.append((fn, a, k))
            return fn

        def unregister(fn):
            exits[:] = [e for e in exits if e[0] != fn]

        atexit.register, atexit.unregister = register, unregister
        threads_before = set(threading.enumerate())
        main = type(sys)("__main__")
        main.__file__ = script
        main.__builtins__ = __builtins__
        host = sys.modules["__main__"]
        sys.modules["__main__"] = main
        rc = 0
        common, mine = None, {}
        shared = os.path.join(sys.path[0], "jxl_photo_common.py")
        try:
            with open(shared, "rb") as f:
                mine["for"] = (shared, hashlib.sha256(f.read()).digest(), job["cwd"],
                               [env.get(k) for k in _EXIFTOOL_READS])
            common = importlib.import_module("jxl_photo_common")
            keep_exiftool(common, mine)
        except Exception:
            common = None           # the script meets it itself, and says it
            sys.modules.pop("jxl_photo_common", None)
        try:
            exec(code_of(script), main.__dict__)
        except SystemExit as e:
            if isinstance(e.code, int):
                rc = e.code & 0xFFFFFFFF
            elif e.code is not None:
                sys.stdout.flush()          # Python's own order
                print(e.code, file=sys.stderr)
                rc = 1
        except BaseException as e:
            sys.stdout.flush()
            traceback.print_exception(type(e), e, e.__traceback__.tb_next)
            rc = 0xC000013A if isinstance(e, KeyboardInterrupt) else 1
        # The end of a process: threads, atexit (last first), logs, streams.
        for t in set(threading.enumerate()) - threads_before:
            if not t.daemon:
                t.join()
        if common is not None:
            leave_exiftool(common, mine, cwd)
        while exits:
            fn, a, k = exits.pop()
            try:
                fn(*a, **k)
            except SystemExit:
                pass
            except BaseException:
                traceback.print_exc()
        logging.shutdown()
        for stream in (sys.stdout, sys.stderr):
            try:
                stream.flush()
            except (OSError, ValueError):
                pass
        # Threads a real end would have cut off: this process ends too.
        t0 = time.monotonic()
        while set(threading.enumerate()) - threads_before and time.monotonic() - t0 < 0.3:
            time.sleep(0.01)
        reuse = not (set(threading.enumerate()) - threads_before)

        atexit.register, atexit.unregister = plain_register, plain_unregister
        sys.modules["__main__"] = host
        for fd in (0, 1, 2):
            os.dup2(nul, fd)
        for name in set(sys.modules) - modules_before:      # the scripts' own modules
            origin = os.path.normcase(getattr(sys.modules[name], "__file__", None) or "")
            if name.startswith("jxl_") or (origin and not origin.startswith(inside)
                                           and "site-packages" not in origin):
                del sys.modules[name]
        main.__dict__.clear()
        for s, h in signals_before.items():
            signal.signal(s, h)
        root = logging.getLogger()
        root.handlers[:] = []
        root.setLevel(logging.WARNING)
        logging.disable(logging.NOTSET)
        for name in set(logging.Logger.manager.loggerDict) - loggers_before:
            del logging.Logger.manager.loggerDict[name]
        logging._handlerList[:] = []
        Image.MAX_IMAGE_PIXELS = max_pixels
        os.chdir(own)
        gc.collect()
        return rc, reuse

    print(json.dumps({"ready": 1}), file=jobs_out, flush=True)
    for line in jobs_in:
        rc, reuse = one(json.loads(line))
        print(json.dumps({"rc": rc, "reuse": reuse}), file=jobs_out, flush=True)
        if not reuse:
            break
    os._exit(0)


# --------------------------------------------------------- the suite's side
def end_tree(p):
    """End the Popen `p` and all that it started: by handles, as the wizard does
    (_end_process_tree of the repository's own common module, whatever scripts are
    under test). Never `taskkill /T`: it goes by numbers, which Windows gives again."""
    if os.name == "nt":
        global _common
        if _common is None:
            import importlib.util
            spec = importlib.util.spec_from_file_location(
                "script_host_common", os.path.join(os.path.dirname(os.path.dirname(
                    os.path.abspath(__file__))), "jxl_photo_common.py"))
            _common = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = _common
            spec.loader.exec_module(_common)
        try:
            _common._end_process_tree(p)
        except OSError:
            pass
    p.kill()


_common = None


class _Host:
    def __init__(self):
        self.p = subprocess.Popen(
            [sys.executable, os.path.abspath(__file__)], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
            cwd=os.path.dirname(os.path.abspath(__file__)))
        self.jobs = 0
        self.ready = False

    def _line(self, timeout):
        got = []
        t = threading.Thread(target=lambda: got.append(self.p.stdout.readline()), daemon=True)
        t.start()
        t.join(timeout)
        if t.is_alive():
            raise subprocess.TimeoutExpired("script host", timeout)
        return got[0] if got else ""

    def ask(self, job, timeout):
        """The exit code, or None: the process ended without an answer."""
        if not self.ready:
            if not self._line(300):
                return None
            self.ready = True
        self.p.stdin.write(json.dumps(job) + "\n")
        self.p.stdin.flush()
        line = self._line(timeout)
        if not line:
            return None
        self.jobs += 1
        answer = json.loads(line)
        if not answer["reuse"] or self.jobs >= JOBS_PER_HOST:
            self.end()
        return answer["rc"]

    def _forget(self):
        global _host
        if _host is self:
            _host = None

    def end(self):
        self._forget()
        try:
            self.p.stdin.close()
        except OSError:
            pass

    def kill(self):
        self._forget()
        end_tree(self.p)
        self.p.wait()


_host = None
_lock = threading.Lock()
_TAKEN = {"capture_output", "stdout", "stderr", "stdin", "text", "universal_newlines",
          "encoding", "errors", "timeout", "env", "cwd", "check"}
# Read by Python (or by Windows, for the tools) at the start of a process: a
# call that changes one gets its own.
_AT_START = ("PYTHONPATH", "PYTHONHOME", "PYTHONUTF8", "PYTHONWARNINGS", "PYTHONDEVMODE",
             "PYTHONOPTIMIZE", "PYTHONUSERBASE", "PYTHONNOUSERSITE", "PYTHONHASHSEED",
             "PYTHONLEGACYWINDOWSSTDIO", "PYTHONUNBUFFERED", "PATH")


def takes(args, kwargs):
    """Whether this subprocess.run call can go to the ready process: a script
    run as a program, its output captured, nothing to type into it."""
    if os.name != "nt" or not isinstance(args, (list, tuple)) or len(args) < 2 \
            or str(args[0]) != sys.executable or set(kwargs) - _TAKEN:
        return False
    if os.path.basename(str(args[1])) not in SCRIPTS or not os.path.isabs(str(args[1])) \
            or not os.path.isfile(str(args[1])):
        return False
    rest = [str(a) for a in args[2:]]
    if "--serve" in rest or rest[:1] == ["setup"]:
        return False
    if kwargs.get("stdin") not in (None, subprocess.DEVNULL):
        return False
    if kwargs.get("capture_output"):
        if kwargs.get("stdout") is not None or kwargs.get("stderr") is not None:
            return False
    elif kwargs.get("stdout") != subprocess.PIPE \
            or kwargs.get("stderr") not in (subprocess.PIPE, subprocess.STDOUT):
        return False
    env = kwargs.get("env")
    return env is None or all(env.get(k) == os.environ.get(k) for k in _AT_START)


def run(args, kwargs):
    """subprocess.run for a call `takes()` accepts; None: do it yourself."""
    global _host
    if not _lock.acquire(blocking=False):
        return None                     # two scripts at once: a process each
    folder = tempfile.mkdtemp(prefix="jxlphoto_host_")
    try:
        if _host is None or _host.p.poll() is not None:
            _host = _Host()
        host = _host
        out = os.path.join(folder, "out")
        err = out if kwargs.get("stderr") == subprocess.STDOUT else os.path.join(folder, "err")
        env = kwargs.get("env")
        job = {"argv": [os.fspath(a) if isinstance(a, os.PathLike) else a for a in args[1:]],
               "out": out, "err": err, "cwd": os.fspath(kwargs.get("cwd") or os.getcwd()),
               "env": dict(os.environ if env is None else env)}
        timeout = kwargs.get("timeout")
        try:
            rc = host.ask(job, timeout)
        except subprocess.TimeoutExpired:
            host.kill()
            raise subprocess.TimeoutExpired(args, timeout) from None
        except OSError:
            rc = None
        if rc is None:                  # it ended in the middle: as the script did
            host._forget()
            rc = host.p.wait()
        data = []
        for path in ((out,) if err == out else (out, err)):
            try:
                with open(path, "rb") as f:
                    data.append(f.read())
            except FileNotFoundError:
                data.append(b"")
        if err == out:
            data.append(None)
        if any(kwargs.get(k) for k in ("text", "universal_newlines", "encoding", "errors")):
            enc = kwargs.get("encoding") or locale.getpreferredencoding(False)
            data = [d if d is None else d.decode(enc, kwargs.get("errors") or "strict")
                    .replace("\r\n", "\n").replace("\r", "\n") for d in data]
        done = subprocess.CompletedProcess(args, rc, data[0], data[1])
        if kwargs.get("check"):
            done.check_returncode()
        return done
    finally:
        _lock.release()
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    _host_main()

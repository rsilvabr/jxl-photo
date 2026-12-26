"""What a program of the package does with a console, and with none.

Both programs are console programs to Windows, so whoever starts one waits for it
and hears its exit code: a prompt, a PowerShell script, a .bat, a task. The one
with the window asks Windows for no console of its own (package/jxl-photo.spec),
which Windows 11 24H2 and later grant. As the window it leaves whatever console it
is in: one of its own goes with that, one of a prompt stays with the prompt.

- Pipes, files and a console somebody handed over stay as they are.
- With no console and no pipe (a scheduled task) words go nowhere, and a question
  finds the end of the input.
- Whoever reads may be gone, or never have been there: nothing on the way out may
  fail for that, let alone wait.
"""
import os
import sys

STREAMS = ((0, -10, "stdin", "r", "CONIN$"), (1, -11, "stdout", "w", "CONOUT$"), (2, -12, "stderr", "w", "CONOUT$"))


def _k():
    import ctypes
    from ctypes import wintypes as w
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetStdHandle.restype, k.GetStdHandle.argtypes = ctypes.c_void_p, [w.DWORD]
    k.SetStdHandle.argtypes = [w.DWORD, ctypes.c_void_p]
    k.GetFileType.argtypes = [ctypes.c_void_p]
    k.GetConsoleMode.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    k.GetConsoleProcessList.argtypes = [ctypes.POINTER(w.DWORD), w.DWORD]
    return k


def users(k=None):
    """How many programs are in this one's console; 0: there is no console."""
    import ctypes
    return (k or _k()).GetConsoleProcessList((ctypes.c_ulong * 2)(), 2)


def let_go(k=None):
    """For the window: it leaves its console, so that Ctrl+C there, or closing it,
    does not end a conversion. One that Windows opened for this program alone is
    gone with that; one with somebody else in it (a prompt, a .bat) stays as it is:
    theirs is never hidden or closed."""
    import ctypes
    k = k or _k()
    if not users(k):
        return False
    lost = [x for x in STREAMS if k.GetConsoleMode(k.GetStdHandle(x[1] & 0xFFFFFFFF), ctypes.byref(ctypes.c_ulong()))]
    # FreeConsole closes those handles by their numbers, and C's own table closes
    # them once more when something else is put there. A new handle that got such a
    # number in between would be closed with it, and what is written there would end
    # in the next file that is opened. So the new place is opened while the old
    # numbers are taken, and all three are given up before anything new is made.
    new = os.open(os.devnull, os.O_RDWR | os.O_BINARY)
    k.FreeConsole()
    for x in lost:
        try:
            os.close(x[0])
        except OSError:                              # "no such handle": as it should be
            pass
    for x in lost:
        os.dup2(new, x[0])
        _stream(k, x)
    os.close(new)
    return True


def ready():
    """For a command: its streams, and quiet children where there is no console."""
    there = users() > 0
    fill(there)
    if not there:
        quiet()


def fill(there):
    """Every stream that is missing gets a place: the console when there is one,
    else nowhere. Also below Python, for the programs started from here."""
    import msvcrt
    k = _k()
    for x in STREAMS:
        fd, number, name, _, console = x
        h = k.GetStdHandle(number & 0xFFFFFFFF)
        good = h not in (None, 0, 0xFFFFFFFFFFFFFFFF) and k.GetFileType(h) != 0
        if good and getattr(sys, name) is not None:
            continue
        got = -1
        if there and not good:
            try:
                got = os.open(console, os.O_RDWR | os.O_BINARY)
            except OSError:
                pass
        elif good:
            got = msvcrt.open_osfhandle(h, os.O_BINARY | (os.O_RDONLY if fd == 0 else os.O_WRONLY))
        if got < 0:
            got = os.open(os.devnull, os.O_RDWR | os.O_BINARY)
        if got != fd:
            os.dup2(got, fd)
            if not good:                              # (else it would close the handle that was given)
                os.close(got)
        _stream(k, x)


def _stream(k, x):
    """Python's stream, and Windows' idea of it, for what lies at this number now."""
    import msvcrt
    fd, number, name, mode, _ = x
    os.set_inheritable(fd, True)
    k.SetStdHandle(number & 0xFFFFFFFF, msvcrt.get_osfhandle(fd))
    stream = open(fd, mode, encoding="utf-8", errors="replace", closefd=False)
    if fd and (fd == 2 or stream.isatty()):
        stream.reconfigure(line_buffering=True)
    setattr(sys, name, stream)
    setattr(sys, f"__{name}__", stream)


def quiet():
    """Without a console Windows would open one, in full view, for every cjxl a
    script starts. Such a start also loses the streams nobody named: they are
    named here."""
    import subprocess
    start = subprocess.Popen.__init__
    own = subprocess.CREATE_NEW_CONSOLE | subprocess.DETACHED_PROCESS

    def without(self, *a, **k):
        flags = k.get("creationflags", 0)
        if len(a) < 14 and not flags & own:
            k["creationflags"] = flags | subprocess.CREATE_NO_WINDOW
            if len(a) < 4 and all(k.get(n) is None for n in ("stdin", "stdout", "stderr")):
                k.update(stdin=0, stdout=1, stderr=2)
        start(self, *a, **k)
    subprocess.Popen.__init__ = without


# --- the way out ------------------------------------------------------------------------------

def _nowhere(fd):
    """What still waits to be written to a reader who is gone goes nowhere."""
    try:
        n = os.open(os.devnull, os.O_WRONLY | os.O_BINARY)
        os.dup2(n, fd)
        os.close(n)
    except OSError:
        pass


def _alive(stream, fd):
    """Can its words be written? None (there never was a stream) is no trouble."""
    try:
        if stream is not None:
            stream.flush()
        return True
    except (OSError, ValueError, AttributeError):
        _nowhere(fd)
        try:
            stream.flush()
        except (OSError, ValueError, AttributeError):
            pass
        return False


def say(text):
    """To stderr, when somebody hears it. It never fails."""
    try:
        print(text, file=sys.stderr, flush=True)
    except (OSError, ValueError, AttributeError):
        _alive(sys.stderr, 2)


def say_error():
    """The error that is being handled, whole, the same way."""
    import traceback
    say(traceback.format_exc().rstrip())


def end(code):
    """The end of the process, with this exit code whatever has become of whoever
    listened. One more Ctrl+C must not cut the clean-up of a script short."""
    try:
        import signal
        signal.signal(signal.SIGINT, signal.SIG_IGN)
    except (ImportError, ValueError):
        pass
    alive = [_alive(sys.stdout, 1), _alive(sys.stderr, 2)]
    if all(alive):
        sys.exit(code)
    # Python's own way out would write there once more, and call the failure 120.
    import atexit
    try:
        atexit._run_exitfuncs()                      # what the scripts want done at their end
    except BaseException:
        pass
    os._exit(code)

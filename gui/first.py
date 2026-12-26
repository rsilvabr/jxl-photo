"""A child process that runs one small program of the user's before a preset:
`first.py FOLDER PROGRAM WORD`. It is the one file here that is not
jxl-photo's own, so the door is narrow, and it is checked in this process again:
the folder is the chosen one, the steps file there names this program with this
word, and its bytes are the ones the user allowed. Those bytes are run, not the
file: nothing can be put in between.

`first.py --origin FILE SUM WORDS...` is the same for one other program, which the
settings name with its place and its sum, and for fixed words only (origin.py).
"""
import os
import sys


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    if not __package__:                              # from the sources
        sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != here] + [os.path.dirname(here)]
    from gui import toolkit
    if sys.argv[1:2] == ["--origin"]:
        from gui import origin, stopping
    if not __package__:
        sys.path.pop()                               # the program finds Python's modules and no others
    if sys.argv[1:2] == ["--origin"]:
        mine = origin.allowed()
        data, why = origin.door(mine, *sys.argv[2:4]) if len(sys.argv) > 4 and origin.words(sys.argv[4:]) else (b"", "no words for it")
        if not why:
            stopping.listen()                        # "Stop" is a Ctrl+C: the TIFF at hand stays as it was, or is whole
            return start(data, mine["path"], sys.argv[4:])
        print(f"not started: {why}", file=sys.stderr)
        return sys.exit(2)
    data, why = b"", "not the chosen jxl-photo folder"
    if len(sys.argv) == 4:
        folder, name, word = sys.argv[1:]
        mine = toolkit.chosen()
        if mine and os.path.normcase(os.path.realpath(mine)) == os.path.normcase(os.path.realpath(folder)):
            data, why = toolkit.first_ready(folder, name, word)
    if why:
        print(f"not started: {why}", file=sys.stderr)
        return sys.exit(2)
    start(data, os.path.join(os.path.abspath(folder), name), [word])


def start(data, file, words):
    """These bytes as the program `file`, with these words; nothing comes after it."""
    sys.argv = [file, *words]
    sys.dont_write_bytecode = True
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    import types
    m = types.ModuleType("__main__")
    m.__file__ = file
    kept = sys.modules["__main__"]                   # noqa: F841 (its names are still in use here)
    sys.modules["__main__"] = m
    exec(compile(data, file, "exec", dont_inherit=True), m.__dict__)


if __name__ == "__main__":
    main()

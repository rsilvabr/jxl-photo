"""The scripts' bytecode, kept once for the whole suite and taken along (tests only).

The six scripts are 46 000 lines. Python keeps the bytecode of what is imported, never that of a
file it runs as a program or that `runpy` runs; and the window's own programs keep none at all.
So a test that copies the scripts, or that starts one through a few lines of its own, had them
compiled again at every start: 1.5 to 3 s of processor each time.

Every bytecode here is CHECKED BY CONTENT (PEP 552: Python compares the hash of the source, never
its date): a script that a test changes, or a fault planted in one, never runs as its old self.
"""
import importlib.util
import py_compile
import shutil
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent
_HEAD = importlib.util.MAGIC_NUMBER + b"\x03\0\0\0"


def keep(source) -> None:
    """The bytecode of `source` in the __pycache__ beside it, made again only when it is not of
    these very bytes. For a copy that a test has changed: call it after the change."""
    source = Path(source)
    try:
        want = importlib.util.source_hash(source.read_bytes())
        cached = Path(importlib.util.cache_from_source(str(source)))
        try:
            with open(cached, "rb") as f:
                if f.read(16) == _HEAD + want:
                    return
        except OSError:
            pass
        py_compile.compile(str(source), cfile=str(cached), doraise=True,
                           invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH)
    except (OSError, ValueError, SyntaxError, py_compile.PyCompileError):
        pass            # only slower: every start compiles it, as before


def copy_scripts(folder, names=None):
    """The scripts of this repository (all six, or these) into `folder`, with their kept
    bytecode in its __pycache__: a jxl-photo folder of a test's own."""
    folder = Path(folder)
    if names is None:
        from gui import toolkit
        names = toolkit.SCRIPTS
    for name in names:
        shutil.copy2(_REPO / name, folder)
        kept = Path(importlib.util.cache_from_source(str(_REPO / name)))
        if kept.is_file():
            (folder / "__pycache__").mkdir(exist_ok=True)
            shutil.copy2(kept, folder / "__pycache__")
    return folder


def names_in(folder):
    """The names in a jxl-photo folder but for the bytecode copy_scripts put there -- and only
    that: anything else in its __pycache__ is named too."""
    folder = Path(folder)
    ours = {Path(importlib.util.cache_from_source(str(f))).name for f in _REPO.glob("*.py")}
    found = {f.name for f in folder.iterdir()} - {"__pycache__"}
    cache = folder / "__pycache__"
    return found | {f"__pycache__/{f.name}" for f in (cache.iterdir() if cache.is_dir() else ())
                    if f.name not in ours}


# For the few lines with which a test starts a script (a tool hidden from it, a step counted, a
# moment to be ended at): put it before them and call `run_script(path)` where they would say
# runpy.run_path(path, run_name="__main__"). The same new module under `__main__`, but the bytecode
# kept beside the script when it is of these very bytes. It writes nothing.
RUN = '''
def run_script(path):
    import importlib.util as util, marshal, sys, types
    with open(path, "rb") as f:
        data = f.read()
    try:
        with open(util.cache_from_source(path), "rb") as f:
            kept = f.read()
    except OSError:
        kept = b""
    if kept[:16] == util.MAGIC_NUMBER + b"\\x03\\0\\0\\0" + util.source_hash(data):
        code = marshal.loads(kept[16:])
    else:
        code = compile(data, path, "exec", dont_inherit=True)
    main, was = types.ModuleType("__main__"), sys.modules["__main__"]
    main.__file__, sys.argv[0], sys.modules["__main__"] = path, path, main
    try:
        exec(code, main.__dict__)
    finally:
        sys.modules["__main__"] = was
'''

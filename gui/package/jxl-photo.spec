# PyInstaller: two programs over one _internal, the window (it answers the menu's
# commands too) and the menu. Their names are in gui/paths.py. Run by build.py.
import importlib.util
import json
import os
import sys
from PyInstaller.utils.hooks import collect_all, collect_submodules
from PyInstaller.utils.win32.winmanifest import _DEFAULT_MANIFEST_XML

ROOT = os.path.abspath(os.path.join(SPECPATH, "..", ".."))
WORK = os.environ["JXLGUI_BUILD"]

# The scripts ship as plain files in scripts/ and run from there. They are
# named here only so that everything they import is packed, and are taken out
# again below: a second copy inside the program could be the one that runs.
sys.path.insert(0, ROOT)
from gui.paths import MENU, WINDOW
from gui.toolkit import SCRIPTS as FILES
SCRIPTS = [f[:-3] for f in FILES]
# The window's own modules, all of them: some are only started as a child.
OWN = ["gui." + f[:-3] for f in sorted(os.listdir(os.path.join(ROOT, "gui"))) if f.endswith(".py") and f != "__init__.py"]
# The files of that folder may be newer than this build, so all of Python's own
# library is packed and not only what these versions import.
LEFT_OUT = {"tkinter", "idlelib", "turtle", "turtledemo", "test", "lib2to3", "ensurepip", "antigravity", "this",
            "pydoc_data", "venv"}
LIBRARY = [m for m in sorted(sys.stdlib_module_names) if not m.startswith("_") and m not in LEFT_OUT and
           importlib.util.find_spec(m)]
for m in ("concurrent", "ctypes", "email", "http", "importlib", "json", "logging", "multiprocessing", "sqlite3",
          "urllib", "xml", "zipfile"):
    LIBRARY += collect_submodules(m)
datas = [(os.path.join(ROOT, "gui", "web"), "gui/web"), (os.path.join(ROOT, "gui", "icon.ico"), "gui")]
binaries, hidden = [], SCRIPTS + LIBRARY + OWN + ["webview.platforms.winforms", "webview.platforms.edgechromium"]
for pkg in ("imagecodecs", "tifffile", "rich"):
    d, b, h = collect_all(pkg)
    datas, binaries, hidden = datas + d, binaries + b, hidden + h

# One look at what both need. Their two starting files differ and nothing else.
a = Analysis([os.path.join(ROOT, "jxl_photo_gui.pyw"), os.path.join(ROOT, "gui", "package", "cui.py")],
             pathex=[ROOT], datas=datas, binaries=binaries, hiddenimports=hidden,
             excludes=["tkinter", "matplotlib", "IPython", "pytest", "setuptools", "pip",
                       "webview.platforms.cef", "webview.platforms.qt", "webview.platforms.gtk",
                       "webview.platforms.cocoa", "webview.platforms.android"])
a.pure = [m for m in a.pure if m[0] not in SCRIPTS]
a.datas = [d for d in a.datas if not d[0].endswith(".jar")]      # pywebview's part for Android
menu_only = [m for m in a.pure if m[0].split(".")[0] not in ("webview", "clr", "clr_loader", "pythonnet", "bottle", "proxy_tools")]


# Both are console programs: whoever starts one waits for it and gets its exit code.
# The window asks for no console of its own (consoleAllocationPolicy). Windows 11
# 24H2, build 26100, and later grant that; before, the element is not known and
# gui/console.py closes the console at the start (let_go). PyInstaller's own
# hide_console is no help there: in Windows Terminal it can't hide, and may touch
# a window with other tabs in it.
NO_CONSOLE = _DEFAULT_MANIFEST_XML.decode().replace("<windowsSettings>", """<windowsSettings>
      <consoleAllocationPolicy xmlns="http://schemas.microsoft.com/SMI/2024/WindowsSettings">detached</consoleAllocationPolicy>""")
assert NO_CONSOLE.count("consoleAllocationPolicy") == 2, "PyInstaller's manifest is another one now"


def program(name, start, modules, manifest=None):
    others = {"jxl_photo_gui", "cui"} - {start}
    return EXE(PYZ(modules), [s for s in a.scripts if s[0] not in others], [], exclude_binaries=True, name=name, console=True, manifest=manifest,
               disable_windowed_traceback=True, icon=os.path.join(ROOT, "gui", "icon.ico"),
               version=os.path.join(WORK, name + ".version.txt"), upx=False)


# For build.py: where each thing inside comes from, so that each has its licence.
with open(os.path.join(WORK, "inside.json"), "w", encoding="utf-8") as f:
    json.dump(sorted({str(x[1]) for part in (a.pure, a.binaries, a.datas) for x in part if x[1] and x[1] != "-"}), f)
COLLECT(program(WINDOW, "jxl_photo_gui", a.pure, NO_CONSOLE), program(MENU, "cui", menu_only),
        a.binaries, a.datas, name="jxl-photo", upx=False)

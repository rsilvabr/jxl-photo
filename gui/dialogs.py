"""The Windows file and folder dialogs (IFileOpenDialog).

The program's own window calls choose() on a thread of its own. For the Edge
window it is a small program, `dialogs.py files|folder|folders TITLE [START]`, that
prints the chosen paths as a JSON list (`dialogs.py save TITLE START NAME`: where a file goes); without a parent the dialog would open
behind the window, so it then belongs to whatever window is in front."""
import ctypes
import json
import sys
from ctypes import POINTER, byref, c_void_p, c_wchar_p, wintypes

ole32 = ctypes.OleDLL("ole32")
shell32 = ctypes.OleDLL("shell32")
user32 = ctypes.WinDLL("user32")
user32.GetForegroundWindow.restype = wintypes.HWND

FILTERS = [("TIFF, JPEG XL, JPEG, PNG", "*.tif;*.tiff;*.jxl;*.jpg;*.jpeg;*.png"), ("*.*", "*.*")]
ONE = {"archive": [("zip, 7z", "*.zip;*.7z")], "icc": [("ICC, ICM", "*.icc;*.icm")], "origin": [("photo_origin_tag.py", "photo_origin_tag.py")]}       # one file, of these


class GUID(ctypes.Structure):
    _fields_ = [("b", ctypes.c_ubyte * 16)]

    def __init__(self, s):
        import uuid
        super().__init__((ctypes.c_ubyte * 16)(*uuid.UUID(s).bytes_le))


class Spec(ctypes.Structure):
    _fields_ = [("name", c_wchar_p), ("spec", c_wchar_p)]


def call(obj, index, *args, types=()):
    """Method `index` of a COM object's table; raises OSError on a failure."""
    table = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents
    f = ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p, *types)(table[index])
    return f(obj, *args)


def item_path(item):
    p = c_wchar_p()
    call(item, 5, ctypes.c_int(0x80058000 - (1 << 32)), byref(p),
         types=(ctypes.c_int, POINTER(c_wchar_p)))
    s = p.value
    ole32.CoTaskMemFree(p)
    return s


def choose(kind, title, start="", parent=None):
    """The chosen paths, [] when cancelled. Blocks; call it on a thread that is
    nobody else's (it becomes a single-threaded apartment)."""
    ole32.CoInitializeEx(None, 2)
    d = c_void_p()
    ole32.CoCreateInstance(byref(GUID("DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7")), None, 1,
                           byref(GUID("D57C7288-D4AD-4768-BE02-9D969532D960")), byref(d))
    # Its own memory of the last folder, apart from every other Python program's.
    call(d, 24, byref(GUID("8C1E5B0A-6E0B-4C53-9B4E-4A5B7C2D9F11")), types=(c_void_p,))
    opts = wintypes.DWORD()
    call(d, 10, byref(opts), types=(POINTER(wintypes.DWORD),))
    # FORCEFILESYSTEM | PATHMUSTEXIST | NOCHANGEDIR, then PICKFOLDERS or many files
    flags = opts.value | 0x40 | 0x800 | 0x8 | (0x20 if kind == "folder" else 0x20 | 0x200 if kind == "folders" else 0x1000 if kind in ONE else 0x200 | 0x1000)
    call(d, 9, flags, types=(wintypes.DWORD,))
    if title:
        call(d, 17, title, types=(c_wchar_p,))
    if kind not in ("folder", "folders"):
        filters = ONE.get(kind, FILTERS)
        arr = (Spec * len(filters))(*[Spec(a, b) for a, b in filters])
        call(d, 4, len(filters), arr, types=(wintypes.UINT, c_void_p))
    if start:
        folder = c_void_p()
        try:
            shell32.SHCreateItemFromParsingName(c_wchar_p(start), None, byref(
                GUID("43826D1E-E718-42EE-BC55-A1E261C37BFE")), byref(folder))
            call(d, 12, folder, types=(c_void_p,))
        except OSError:
            pass
    try:
        call(d, 3, parent or user32.GetForegroundWindow(), types=(wintypes.HWND,))
    except OSError:
        return []                                  # cancelled
    items, n = c_void_p(), wintypes.DWORD()
    call(d, 27, byref(items), types=(POINTER(c_void_p),))
    call(items, 7, byref(n), types=(POINTER(wintypes.DWORD),))
    out = []
    for i in range(n.value):
        it = c_void_p()
        call(items, 8, i, byref(it), types=(wintypes.DWORD, POINTER(c_void_p)))
        out.append(item_path(it))
    return out


def _save_dialog(title, start, name):
    """IFileSaveDialog, ready to be shown: a PNG, and Windows asks before it takes the name of a file that is there."""
    d = c_void_p()
    ole32.CoCreateInstance(byref(GUID("C0B4E2F3-BA21-4773-8DBA-335EC946EB8B")), None, 1,
                           byref(GUID("84BCCD23-5FDE-4CDB-AEA4-AF64B83D78AB")), byref(d))
    call(d, 24, byref(GUID("2F0A7C1E-93B5-4D0C-8A6E-61C7D5B0E4A2")), types=(c_void_p,))
    opts = wintypes.DWORD()
    call(d, 10, byref(opts), types=(POINTER(wintypes.DWORD),))
    call(d, 9, opts.value | 0x40 | 0x800 | 0x8 | 0x2 | 0x8000, types=(wintypes.DWORD,))      # + OVERWRITEPROMPT, NOREADONLYRETURN
    call(d, 17, title, types=(c_wchar_p,))
    arr = (Spec * 1)(Spec("PNG", "*.png"))
    call(d, 4, 1, arr, types=(wintypes.UINT, c_void_p))
    call(d, 22, "png", types=(c_wchar_p,))
    call(d, 15, name, types=(c_wchar_p,))
    folder = c_void_p()
    try:
        shell32.SHCreateItemFromParsingName(c_wchar_p(start), None, byref(GUID("43826D1E-E718-42EE-BC55-A1E261C37BFE")), byref(folder))
        call(d, 12, folder, types=(c_void_p,))
    except OSError:                                  # it is gone: Windows' own choice then
        pass
    return d


def save_as(title, start, name, parent=None):
    """[the path that was chosen], [] when cancelled. As choose(): on a thread that is nobody else's."""
    ole32.CoInitializeEx(None, 2)
    d = _save_dialog(title, start, name)
    try:
        call(d, 3, parent or user32.GetForegroundWindow(), types=(wintypes.HWND,))
    except OSError:
        return []                                  # cancelled
    item = c_void_p()
    call(d, 20, byref(item), types=(POINTER(c_void_p),))
    return [item_path(item)]


def main():
    try:
        ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
    except OSError:
        pass
    r = save_as(*sys.argv[2:5]) if sys.argv[1] == "save" else choose(sys.argv[1], *sys.argv[2:4])
    sys.stdout.buffer.write(json.dumps(r).encode("utf-8"))
    sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()

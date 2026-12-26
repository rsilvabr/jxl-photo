#!/usr/bin/env python3
"""JXL Photo, the window. Double-click, or drop photos or a folder on this file."""
import os
import sys


def complain(text):
    # A command (jxl-photo.exe --run-preset ...) may run where nobody can close a box.
    try:
        if len(sys.argv) > 1 and not os.path.exists(sys.argv[1]):
            print(text, file=sys.stderr, flush=True)
            return
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, "JXL Photo", 0x10)
    except (AttributeError, OSError, ValueError):
        pass                                # nobody hears it


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    end = sys.exit
    try:
        from gui.console import end
        from gui.program import main
        code = main()
    except KeyboardInterrupt:               # Ctrl+C at a console, or "stop", a moment too early or too late
        code = 130
    except ImportError as e:
        complain(f"{e}\n\npip install tifffile numpy pillow rich imagecodecs")
        code = 1
    except Exception as e:
        complain(f"{type(e).__name__}: {e}")
        code = 1
    end(code)

"""The menu's program, jxl-photo-cui.exe: jxl-photo's menu in a console, and its commands (gui/menu.py)."""
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    from gui import console, menu
    try:
        console.ready()
        code = menu.main()
    except KeyboardInterrupt:
        code = 130
    console.end(code)

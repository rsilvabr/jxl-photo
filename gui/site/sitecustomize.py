"""Python imports this by itself in every process that has this folder on
PYTHONPATH. From the sources that is how a script the window started, and the
scripts that one starts, learn to stop without a console. The packed program
does it in program.py."""
import os

if os.environ.get("JXLGUI_STOP"):
    import runpy
    runpy.run_path(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "stopping.py"))["listen"]()

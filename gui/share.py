"""One of the scripts, told that others like it work beside it:
`share.py SCRIPTS_FOLDER HOW_MANY SCRIPT.py OPTIONS`.

A conversion runs a few scripts side by side, each with one photo at a time.
Each then takes itself for the only one and lets its cjxl open a thread for
every core: sixteen of them, five hundred threads on 32 cores. The scripts have
a rule for sharing the cores among their own workers (_cjxl_threads_for, in
jxl_photo_common.py); here it is asked for as many as there really are. The
rule stays theirs, and so does every byte: cjxl writes the same file with any
number of threads.
"""
import os
import runpy
import sys


def main():
    folder, many, script = sys.argv[1:4]
    many = int(many)
    sys.path.insert(0, folder)
    sys.dont_write_bytecode = True
    import jxl_photo_common as common
    rule = getattr(common, "_cjxl_threads_for", None)
    if rule:                                         # another release may not have it: then every core, as before
        common._cjxl_threads_for = lambda n: rule(max(many, int(n or 0)))
    sys.argv = [os.path.join(folder, script)] + sys.argv[4:]
    runpy.run_path(sys.argv[0], run_name="__main__")


if __name__ == "__main__":
    main()

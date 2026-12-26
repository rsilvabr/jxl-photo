"""The TIFF decoder in serve mode, told which JXLs of a folder to take:
`pages.py SCRIPTS_FOLDER LIST --serve OPTIONS`.

The pages of one scan are several JXLs, and the decoder joins those it finds in
the folder it is given. Copied to a folder of their own they were joined too,
but the TIFF then named that passing folder as its source, and a later run over
the masters refused it. So the decoder runs over the folder itself; only its
list of files is cut down to the ones in LIST (JSON, written before each job).
"""
import json
import os
import sys


def main():
    folder, listed = sys.argv[1:3]
    sys.path.insert(0, folder)
    sys.dont_write_bytecode = True
    import jxl_tiff_decoder as de
    find = de.find_jxls_flat

    def only(path):
        with open(listed, encoding="utf-8") as f:
            mine = {os.path.normcase(p) for p in json.load(f)}
        return [p for p in find(path) if os.path.normcase(str(p)) in mine]
    de.find_jxls_flat = only
    sys.argv = [de.__file__] + sys.argv[3:]
    de._common._ctrl_c_stops_children(de._G)
    sys.exit(de._common._serve(de._G, de.main, sys.argv[1:]))


if __name__ == "__main__":
    main()

"""A child process: are these JXLs still what they were? Questions about the picture itself, which the
two looks of the scripts leave open, answered by the scripts' own functions. It writes nothing beside photos.

    sound.py SCRIPTS LANES       stdin: {"packed": [JXL, ...]} or {"pictures": [JXL, ...]}
                                 stdout: a line for each file as soon as it is known, then {"over": true}

packed    a JXL whose JPEG does not come back
          {"path", "opens": is its picture whole? true: the file is the very one its line in checksums.md5 (.jxl-md5)
           was written for, or djxl decoded it; false: djxl said no twice, the second time from the disk; null: nobody could tell,
           "named": the MD5 of the JPEG it was made from, by its line, or null}
pictures  any other JXL. {"path", "size", "date", "state": is the picture the one its integrity record names? ok, bad, none (it
           has no such record: from before 2.31.1, or of another program), unread}. Each of these is read whole. Then, once,
          {"decode": how many have none, "seconds": about how long it takes}, and for each of them
          {"path", "size", "date", "opens": as above, "seconds": its share of that}: it is decoded whole. **That a picture opens
           does not say that it is the one it was**: one bit of a lossless JXL can be another, and it opens.
          size, date: of the file that was asked, null when it was another afterwards.
"""
import json
import logging
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LANES, PIXELS = 4, 60e6                              # files decoded at a time (each takes its share of the memory), and how many pixels a second that are, to begin with
BATCH = 200                                          # files ExifTool is asked about at a time


def main():
    out, pen = sys.stdout, threading.Lock()
    sys.stdout = sys.stderr                          # nothing but answers on stdout
    sys.path.insert(0, sys.argv[1])
    sys.dont_write_bytecode = True
    import jxl_jpeg_transcoder as tr
    import jxl_photo_common as common
    logging.disable(logging.CRITICAL)
    why = common._use_chosen_programs(Path(sys.argv[1]).resolve(), "jxl_jpeg_transcoder.py")
    if why:
        sys.exit(why)
    q, lanes = json.loads(sys.stdin.readline()), max(1, int(sys.argv[2]))

    def say(**d):
        with pen:
            out.write(json.dumps(d) + "\n")
            out.flush()

    def decodes(f):
        """True, False or None by one question to djxl. It says the words of a damaged file also without memory."""
        try:
            r = subprocess.run(["djxl", str(f), "--disable_output"], stdin=subprocess.DEVNULL, capture_output=True, timeout=tr.CODEC_TIMEOUT, check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.SubprocessError):
            return None
        said = r.stderr.lower()
        if r.returncode == 0:
            return True
        return False if r.returncode == 1 and b"couldn't load" not in said and any(w in said for w in (b"error", b"fail")) and tr._room_for_jpeg(f) else None

    def opens(f):
        now = tr._whole_md5(f)
        if now is None:
            return None
        if now == (tr.read_jxl_self_hash_db(f) or "").lower():               # it is the file its own line was written for
            return True
        first = decodes(f)
        if first is None:
            return None
        if first is False:
            tr._read_from_disk_next(f)
            again = decodes(f)
            return False if again is False else None                      # (once yes and once no is no answer)
        return True

    def packed(path):
        f = Path(path)
        try:
            say(path=path, opens=opens(f), named=tr._jpeg_named(f))
        except Exception:                            # noqa: BLE001 (an answer that does not come says nothing about the file)
            say(path=path, opens=None, named=None)

    def held(path, ask):
        """ask(the file), and its size and date, when these are the same afterwards."""
        was = common._stat_identity(path)
        try:
            a = ask(Path(path))
        except Exception:                            # noqa: BLE001 (an answer that does not come says nothing about the file)
            a = None
        size, date = was if was and common._stat_identity(path) == was else (None, None)
        return a, {"path": path, "size": size, "date": date}

    def picture(path, tokens):
        state, of = held(path, lambda f: common._codesum_problem(None, f, tokens=tokens, count=False)[0])
        if state == "none":
            bare.append((path, (common._header_pixels(path) or 24e6) / PIXELS))
        say(**of, state=state or "unread")

    def whole(path, seconds):
        a, of = held(path, opens)
        say(**of, opens=a, seconds=seconds)

    bare = []
    with ThreadPoolExecutor(lanes) as pool:
        list(pool.map(packed, q.get("packed") or ()))
        files = q.get("pictures") or []
        for i in range(0, len(files), BATCH):
            some = files[i:i + BATCH]
            marks = tr._read_source_markers_batch([Path(f) for f in some])
            list(pool.map(picture, some, [common._codesum_tokens_of(marks.get(str(Path(f)))) for f in some]))
    if bare:
        say(decode=len(bare), seconds=sum(s for _, s in bare))
        with ThreadPoolExecutor(min(lanes, LANES)) as pool:
            list(pool.map(whole, *zip(*bare)))
    say(over=True)


if __name__ == "__main__":
    main()

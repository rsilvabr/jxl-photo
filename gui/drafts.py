"""What is being made or changed in the page of the folder lists, kept on the disk until it is
saved or thrown away: closing the window, or its end, loses nothing (lists.py).

Each window has one file of its own, `lists/drafts/ID.json` in the data folder, and holds
`ID.lock` for as long as it lives. A draft whose lock nobody holds was left behind: the next
window that opens the page takes the newest of them over. It steers nothing: a list counts
only once jxl-photo's own command has written it.
"""
import json
import os
import re
import time
import uuid

from . import made

SCHEMA = 2                                           # (1: the way of a line held its new folder)


def folder():
    return made.lists_dir() / "drafts"


class Shelf:
    def __init__(self):
        self.id, self.lock, self.was = "", None, None

    def _hold(self, id_):
        """True: this window has it now."""
        import msvcrt
        try:
            folder().mkdir(parents=True, exist_ok=True)
            f = open(folder() / f"{id_}.lock", "a+b")
        except OSError:
            return False
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            f.close()
            return False
        self.id, self.lock = id_, f
        return True

    def keep(self, data):
        """Whole or not at all. False when it could not be written: then it lives in the window alone."""
        text = json.dumps(data, ensure_ascii=False)
        if text == self.was and self.id:
            return True
        if not self.id and not self._hold(uuid.uuid4().hex):
            return False
        f = folder() / f"{self.id}.json"
        new = f.with_suffix(".new")
        try:
            new.write_text(text, "utf-8")
            for n in range(20):
                try:
                    os.replace(new, f)
                    break
                except PermissionError:              # somebody reads it this instant
                    if n == 19:
                        raise
                    time.sleep(0.02)
        except OSError:
            return False
        self.was = text
        return True

    def drop(self):
        """It is saved, or thrown away."""
        if not self.id:
            return
        f = folder() / f"{self.id}.json"
        for x in (f, f.with_suffix(".new")):
            try:
                x.unlink(missing_ok=True)
            except OSError:
                pass
        self.free()
        try:
            f.with_suffix(".lock").unlink(missing_ok=True)
        except OSError:
            pass

    def free(self):
        """The window goes; the draft stays."""
        lock, self.id, self.lock, self.was = self.lock, "", None, None
        if lock:
            lock.close()

    def find(self, kit):
        """The newest draft for this jxl-photo folder that no window holds, taken over; None when there is none."""
        try:
            files = sorted(folder().glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)
        except OSError:
            return None
        for f in files:
            if not re.fullmatch(r"[0-9a-f]{32}", f.stem) or self.id:
                continue
            try:
                d = json.loads(f.read_text("utf-8"))
            except (OSError, ValueError, RecursionError):
                continue
            if isinstance(d, dict) and d.get("schema") == SCHEMA and d.get("kit") == kit and self._hold(f.stem):
                self.was = None
                return d
        return None

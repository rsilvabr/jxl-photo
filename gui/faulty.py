"""Does what failed in a run speak against this computer, and not against the photos?

Memory or a disk that changes a bit now and then: seen on 26 December 2026, 11 of 306 photos in one run, TIFF, JPEG and
PNG, each of them whole in another copy. Every one was refused by a check, and the words beside it pointed elsewhere (a
damaged TIFF, a JXL of an old version). One sentence at the end of the run says it, when

- three photos or more, of two kinds or more (TIFF, JPEG, PNG, JXL), failed the check of what had just been written. One
  kind alone is more likely a fault of a program, or a rule too strict for such pictures; it says nothing;
- or one photo could be read when its JXL was made, and came out damaged when it was read for the check.

Not counted: an original that is damaged from the start (files do get damaged, elsewhere and long ago); a check that could
not be made; a photo that failed in the same way in an earlier run: a fault of the computer seldom hits one photo twice.
"""
import os
import re

MANY, KINDS = 3, 2
KIND = {".tif": "tiff", ".tiff": "tiff", ".jpg": "jpeg", ".jpeg": "jpeg", ".jpe": "jpeg", ".jfif": "jpeg", ".png": "png", ".jxl": "jxl"}
# The scripts' words (jxl_tiff_encoder.py: _is_verdict, jxl_jpeg_transcoder.py: _NOT_THE_PICTURE, jxl_photo_common.py: integrity record).
_CHECK = re.compile(r"round-trip verification failed(?: on page \d+)?: (?!could not verify|the check itself failed|source page )", re.IGNORECASE)
_NO = re.compile(r"the pixel check failed \(|the new JXL fails its own integrity record|MD5 FAIL")
_BACK = re.compile(r"Failed to decode|could not decode losslessly|reconstruction failed|MD5 FAIL")      # of a JXL that was made a moment before (convert.py: _prove)
_TWICE = re.compile(r"round-trip verification failed on page \d+: could not verify: .*(BAD_DATA|does not inflate|incorrect data check)", re.IGNORECASE)


def sign(x):
    """What a photo that failed says of the computer: "no", "twice", or ""."""
    why, kind = x.get("why") or "", KIND.get(os.path.splitext(x["file"])[1].lower())
    if not kind:
        return ""
    if _TWICE.search(why):
        return "twice"
    if x.get("key") == "fail.unproven":
        return "no" if _BACK.search(why) else ""
    return "no" if _CHECK.search(why) or kind != "jxl" and _NO.search(why) else ""      # (a JXL whose JPEG does not come out may be damaged for long)


def of(failed, runs=()):
    """None, or what the page says: {"n": so many photos} or {"a": the name of the one that read differently}. failed:
    [{"file", "why", "key"}]; runs: those before it (memory.py)."""
    signs = {os.path.normcase(x["file"]): (sign(x), x) for x in failed if x.get("file") and sign(x)}
    if signs:
        old = {os.path.normcase(i["file"]) for r in runs for i in r["items"] if i.get("file") and sign(i)}
        signs = {k: s for k, s in signs.items() if k not in old}
    twice = next((x for s, x in signs.values() if s == "twice"), None)
    if len(signs) >= MANY and len({KIND[os.path.splitext(k)[1]] for k in signs}) >= KINDS:
        return {"n": len(signs)}
    return {"a": os.path.basename(twice["file"])} if twice else None

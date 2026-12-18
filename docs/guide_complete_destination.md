# The complete destination

A photo that does not become a perfect JXL is always named at the end of the run, in `--summary-json` and in `jxlphoto_not_perfect.txt` ([the list of imperfect outputs](guide_delete_safely.md#the-list-of-imperfect-outputs)). This page is about the next step: sending its **original** into the JXL's folder, so the destination holds every photo. Archiving TIFFs (the encoder) and JPEGs or PNGs (the transcoder's JPEG/PNG to JXL direction) can do it; a decode and a recompression never do.

## Choose by what matters to you

| `--on-imperfect` | Wizard answer | The original goes to the destination when |
|---|---|---|
| `list` (default) | Only the perfect ones | never: the photo is listed, as before |
| `complete` | Complete destination | part of the picture is left out (layers, pages, a gain map, a Motion Photo), or there is no JXL (a damaged or unsupported source, a pixel check that failed, an unexpected metadata difference) |
| `all` | Everything matters | also when only metadata is left out (a comment segment, a private tag) |

```powershell
py jxl_tiff_encoder.py "D:\2025\190815_Film [FINAL]" --mode 6 --on-imperfect complete
```

The setting `ON_IMPERFECT` at the top of each script does the same for every run; it is not taken from the settings file. In the wizard it is the review's row *Imperfect photos*, saved with the job and its preset, and asked once for every row of a folder list.

## Copied or moved

- **A run that deletes nothing copies.** The source stays where it was.
- **A run that deletes (`--delete-source`) moves.** On one volume it is a rename. On another volume the original is copied into a temp file beside its final name, flushed to the disk, read back and compared with the source (size and MD5) and with the source's own date and size from before the copy; only then does it take its name, and only then is the source deleted, after the same questions the delete gates ask: was Ctrl+C pressed, did the source change, is the copy still its bytes. At any moment the photo exists at least once.
- **Only metadata left out, in a run that deletes,** with `complete`: the original stays at the source, kept by the delete gate as before. With `all` it is moved.

## Where the original goes, and what is never done

- **Into the JXL's folder, under its own name and extension:** `_EXPORT\16B_JXL\DSC_0412.tif` next to `DSC_0412.jxl`.
- **Never the source itself under another name.** When the JXL's folder is the source's folder reached another way (a junction, a symlink, a `subst` drive, a share of a local folder), the original is already there: nothing is sent, deleted or removed. When the file system cannot tell, nothing is either.
- **With `--staging`**, the original goes to the JXL's final folder, never to the staging folder.
- **Never over a file.** A file of another content at that name is left as it is and the photo is listed `original not sent: another file named ... is already in ...`. One of the same content is "already there".
- **Never in place** (mode 8, mode 0 without an output folder): the original is already in the destination.
- **Never in modes 3 and 4** (nor with the transcoder's `--output-suffix`), also for a single file: a copy in the destination folder would be taken again as a photo and converted into a folder inside it, at every run. The list says so per photo; use mode 2, 5, 6 or 7.
- **Never for a photo kept by a safety rule, a policy or the environment** (a tool, the disk, Ctrl+C, a source that could not be deleted): the photo is fine, and the next run, or another option, resolves it. A photo's class is given where the run finds the problem, never read from the words of a message, so a photo or folder named "damaged" or "truncated" changes nothing.
- **Never in a serve process** (photo-backup): it exits 2 before the first job with `--on-imperfect complete` or `all`, a per-class `send`, or `ON_IMPERFECT` set in the script.
- **Refused** (exit 2) with `--no-overwrite-guard`, and in the transcoder with a derivative (`--resize-*`, `--sharpen`, `--icc-profile`, `--to-srgb`).
- **A damaged source is sent as it is**, and listed `damaged`.

A run that sends also checks the pixels of every page it writes, with or without a delete (as `--verify-roundtrip` does): a page that fails is an error with no JXL, and its original is sent like the others. The transcoder checks what it writes in every run.

## One class at a time

`--on-left-out` (only metadata left out), `--on-content-out` (part of the picture left out) and `--on-failed` (no JXL) take `list` or `send` and win over what `--on-imperfect` says for their class:

```powershell
py jxl_jpeg_transcoder.py "D:\Phone" --mode 6 --force-convert --on-failed send
```

## The next runs

- **Every send is recorded.** The JXL's folder holds `jxlphoto_sent_originals.txt`: one line per original this toolkit sent there (its name, size, MD5, copied or moved, the photo it came from, as a path relative to that folder, so a tree moved or copied elsewhere keeps its records). The line is written before the file takes its name; two runs writing into one folder at once take turns (a `.lock` file beside it for an instant). Only a file recorded there, still the bytes recorded, counts as an original sent; a lost or unreadable record means "nothing was sent here", and the run behaves as if this option did not exist. A file of that name that this toolkit did not write is never written over: nothing is sent into its folder (`original not sent: the record of sent originals could not be written`).
- **The record holds no verdict.** What a recorded file is, is decided again at every run from its line and the files as they are then; a run killed half-way leaves nothing that a later run trusts.
- **The copy is not a photo of its own.** Every run leaves out of its sources a recorded original that holds the same bytes as the photo it was sent for (`Left out: ... the original of ... sent to its destination folder earlier`). Without that rule, modes 2, 5, 6 and 7 would stop with "Duplicate output destination".
- **An older original.** When the photo is saved again after its original was sent, the recorded file at that place is no longer the same bytes. It is left out of the run too, with a WARNING naming both files, and listed (`kept or refused by a safety rule`: move or delete it when it is no longer wanted); the new version is converted, and the photo is listed `original not sent: an older original is already there`. The older file is never overwritten nor removed. When the photo's file is not newer than the recorded one (an earlier version put back from a backup), both are called `another version`: keep the one you want.
- **When the photo is gone** (a deleting run archived the new version, or it was deleted by hand), the recorded file is left out with a WARNING while a JXL of that photo is at its place: `the original of ... (no longer there) ...; ... was made from it` when that JXL holds these very bytes (an original moved there), `an original of ... (no longer there) ...; ... was made from another version of it` when it holds another version (it may be the only copy of that version). Neither is ever overwritten nor removed, and no run refuses it. With no JXL there (a photo that cannot be converted), the recorded file is the only copy and is a photo of the run like any other: tried again, listed with its own class.
- **When the photo has the copy's bytes again** (a re-export undone, a restore), the recorded file is its copy again, as on the day it was sent.
- **Any other file of that name there** (another photo put there by hand, a TIFF the toolkit decoded) is not left out: a run that collapses folders stops with "Duplicate output destination" (exit 2), as without this option, and nothing is written over.
- **A moved original stays beside its JXL.** A later run leaves it out (above, "when the photo is gone"); a photo that had no JXL is tried again (an unsupported one ends the run with exit 1 each time, as before).
- **When the photo gets a perfect JXL** (a later version that converts it, `--multipage-mode split` instead of `ignore`), the copy goes, but only while its source is there with the same bytes, so its removal loses nothing; `Removed ...` says so. A copy whose source is gone has become the original and is never removed this way.
- **Running again changes nothing**: a copy already there is "already there".
- **`--dry-run`** says `would copy the original to ...` or `would move ...` in the list and writes nothing.

## What the run says

- A line per photo: `ORIGINAL COPIED | ...`, `ORIGINAL MOVED | ...`, `ORIGINAL ALREADY THERE | ...` (INFO) or `ORIGINAL NOT SENT | ... | why` (WARNING), then `Originals sent to the destination: N copied, M moved, K already there, J not sent`.
- The list's *what was done* names it: `JXL written, source kept; original copied to ...`.
- `--summary-json` adds `originals_copied`, `originals_moved`, `originals_there`, `originals_not_sent` and `originals_removed` (and `originals_would` in a dry run) when the run sends. The wizard's summary adds one line.
- Exit codes do not change.

## If something goes wrong

- **Ctrl+C or a failure during a copy**: the temp file is removed and the source is untouched. A run killed during a copy can leave one temp file (`<id>_<name>.tmp`, at most the photo's size) in the destination folder. A later run that sends that photo, or writes its output, removes it once it is an hour old; when no later run does (the original was moved to a folder outside the input), delete it by hand.
- **A destination that refuses the file, or a full disk**: the photo stays at the source and is listed `original not sent: ...`.
- **A run killed during a move across volumes**: the original can be at both places, never at none. The next run leaves the copy out as long as both are the same bytes.

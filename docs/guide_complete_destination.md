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

## Always copied

- **The original is copied, never moved.** The photo's own file stays where it was, in a run that deletes (`--delete-source`) too: the delete gate never deletes the source of an imperfect JXL, so the copy beside the JXL is a second copy when it is made.
- **How:** into a temp file beside its final name, flushed to the disk, read back and compared with the source (size and MD5) and with the source's own date and size from before the copy; only then does it take its name.

## Where the original goes, and what is never done

- **Into the JXL's folder, under its own name and extension:** `_EXPORT\16B_JXL\DSC_0412.tif` next to `DSC_0412.jxl`.
- **Never the source itself under another name.** When the JXL's folder is the source's folder reached another way (a junction, a symlink, a `subst` drive, a share of a local folder), the original is already there: nothing is sent or removed. When the file system cannot tell, nothing is either.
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

- **Every send is recorded.** The JXL's folder holds `jxlphoto_sent_originals.txt`: one line per original this toolkit copied there (its name, size, MD5, the photo it came from as a path relative to that folder, and the photo's place and bytes as its JXL names them), so a tree moved, copied elsewhere, or reached through a junction or a `subst` drive keeps its records. Any file name is recorded, one starting with `#` too. The line and the file's final name are written together, under a lock (`jxlphoto_sent_originals.txt.lock` beside it for an instant): two runs writing into one folder at once take turns. A lock that cannot be made at all (a folder or a read-only file at its name, a folder where files cannot be created) sends nothing there and says why at once. Only a file recorded there, still the bytes recorded, counts as an original sent; a lost or unreadable record means "nothing was sent here", and the run behaves as if this option did not exist. A file of that name that this toolkit did not write is never written over: nothing is sent into its folder (`original not sent: the record of sent originals could not be written`).
- **The record holds no verdict.** What a recorded file is, is decided again at every run from its line and the files as they are then; a run killed half-way leaves nothing that a later run trusts.
- **The copy is not a photo of its own.** Every run leaves out of its sources a recorded original that holds the same bytes as the photo it was sent for (`Left out: ... the original of ... sent to its destination folder earlier`). Without that rule, modes 2, 5, 6 and 7 would stop with "Duplicate output destination".
- **An older original.** When the photo is saved again after its original was sent, the recorded file at that place is no longer the same bytes. It is left out of the run too, with a WARNING naming both files, and listed (`kept or refused by a safety rule`); the new version is converted, and the photo is listed `original not sent: an older original is already there`. The older file is never overwritten nor removed, and it may be the only copy of its version (after a restore that gave an earlier version today's date): check it before you delete it. When the photo's file is not newer than the recorded one (an earlier version put back from a backup), both are called `another version`: keep the one you want.
- **When the photo is gone** (deleted by hand, or a deleting run archived a newer version of it), the recorded file is left out with a WARNING while a JXL of that photo is at its place: `the copy of ... that this toolkit sent there; ... is no longer there, and ... was made from these same bytes` when that JXL holds this file's bytes, `an original of ... (no longer there) ...; ... was made from another version of it` when it holds another version (it may be the only copy of that version). Neither is ever overwritten nor removed, and no run refuses it. With no JXL there (a photo that cannot be converted), the recorded file is the only copy and is a photo of the run like any other: tried again, listed with its own class.
- **A copy you edited while its photo is there** (`... changed since. ... is still there and is the photo`): left out with a WARNING; the photo is what the run converts, and the copy is never converted, overwritten nor removed. To convert your change, give the copy another name, or move it out of the JXL folder. (The wizard's plan sees only a change of size; the run reads the bytes.)
- **A copy you edited after deleting its photo** (`... this file was changed since`): left out with a WARNING that says which bytes its JXL was made from and what to do. It is never converted over that JXL, overwritten nor removed, with `--overwrite` or `--no-overwrite-guard` too: when the JXL was made from another version of the photo it may be that version's only copy. To convert your edit, give the file another name and convert it under that name, or convert it from a folder whose JXL is not that one; never put it back at the photo's own path while that JXL holds another version: the next run would convert it over that JXL. When the line says the JXL holds only the earlier bytes of this file, you may also move the file out and convert it from there, or remove that JXL.
- **When the photo has the copy's bytes again** (a re-export undone, a restore), the recorded file is its copy again, as on the day it was sent.
- **Any other file of that name there** (another photo put there by hand, a TIFF the toolkit decoded) is not left out: a run that collapses folders stops with "Duplicate output destination" (exit 2), as without this option, and nothing is written over.
- **When the photo gets a perfect JXL** (a later version that converts it, `--multipage-mode split` instead of `ignore`), the copy goes, but only while its source is there with the same bytes, so its removal loses nothing; `Removed ...` says so. A copy whose source is gone has become the original and is never removed this way.
- **Running again changes nothing**: a copy already there is "already there", also in a deleting run that keeps the photo for another reason.
- **A deleting run without `--delete-skipped`** keeps an up-to-date photo (`KEEP source (up to date: ...)`); when its JXL leaves something out, its original is still copied (copying deletes nothing), so an archive made before with `list` is completed by the next `complete` run.
- **The decoder and the transcoder's decode never write over a recorded original**, with `--overwrite`, `--no-overwrite-guard` and `--force-convert` too (`... is an original this toolkit sent there ... it is never written over`): decode into another folder.
- **`--dry-run`** says `would copy the original to ...` in the list and writes nothing.

## What the run says

- A line per photo: `ORIGINAL COPIED | ...`, `ORIGINAL ALREADY THERE | ...` (INFO) or `ORIGINAL NOT SENT | ... | why` (WARNING), then `Originals sent to the destination: N copied, K already there, J not sent`.
- The list's *what was done* names it: `JXL written, source kept; original copied to ...`.
- `--summary-json` adds `originals_copied`, `originals_there`, `originals_not_sent` and `originals_removed` (and `originals_would` in a dry run) when the run sends. The wizard's summary adds one line.
- Exit codes do not change.

## If something goes wrong

- **Ctrl+C or a failure during a copy**: the temp file is removed and the source is untouched. A run killed during a copy can leave one temp file (`<id>_<name>.tmp`, at most the photo's size) in the destination folder. A later run that sends that photo, or writes its output, removes it once it is an hour old; when no later run does (the photo was sent to a folder outside the input), delete it by hand.
- **A destination that refuses the file, or a full disk**: the photo stays at the source and is listed `original not sent: ...`.

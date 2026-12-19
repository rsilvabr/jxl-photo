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

- **By default the original is copied.** The photo's own file stays where it was, in a run that deletes (`--delete-source`) too: the delete gate never deletes the source of an imperfect JXL, so the copy beside the JXL is a second copy when it is made.
- **How:** into a temp file beside its final name, flushed to the disk, read back and compared with the source (size and MD5) and with the source's own date and size from before the copy; only then does it take its name, and its line is written in `jxlphoto_sent_originals.txt` (below).
- **`--move-originals` moves it** (the TIFF encoder only, in a run that deletes): the original is copied exactly as above, and then its source is deleted. Copy, check, delete, on the same disk too: never a rename, nothing written to the JXL or to the record.

```powershell
py jxl_tiff_encoder.py "D:\2025\190815_Film [FINAL]" --mode 6 --on-imperfect complete --delete-source --move-originals
```

  - **Before the source is deleted**, the run asks again, at that moment: was the run stopped (Ctrl+C, a full disk)? Is the photo kept for a safety rule, a policy or the environment (then it is not sent at all)? Has the photo changed since the run read it? For a photo whose JXL leaves something out: did this run's delete checks prove that JXL (every page written or proven to be of this photo as it is now, every JXL at its place, out of `--staging` too), and is its JXL at its place? Are the photo and the copy two files (not one file reached through a junction, a `subst` drive, a share or a hard link)? Does the record name this copy as sent from this photo? Then the copy is flushed to the disk, and under the record's lock both files are read whole and compared with each other and with the record's line (size and MD5), their dates checked again, and only then is the source deleted. Any "no" or "cannot tell" keeps the source: `ORIGINAL COPIED, SOURCE KEPT | <name> | ... source kept: <why>` (a WARNING; the exit code does not change).
  - **Refused** (exit 2, nothing started) without `--delete-source`, without a class sent (`--on-imperfect complete` or `all`, or a per-class `send`), with `--restamp-moved`, with `--no-overwrite-guard`, and in a serve process. The transcoder has no such option. The wizard does not offer it yet and refuses it in the expert flags: run it from a command line.
  - **A run without `--delete-skipped`** does not move the original of a photo whose JXL already existed (the same rule as for deleting sources): the line says `--delete-skipped lets --move-originals move it`.
  - **Stopped at any point** (Ctrl+C, a crash, a power cut), the disk holds the photo (with its copy beside the JXL or not yet; a temp file of a copy cut short goes as described below), or the copy alone beside the JXL: never neither. The next moving run (with `--delete-skipped`, its JXL being up to date) copies or moves what is left. The copy was flushed to the disk before its name and again before the source is deleted.
  - **Afterwards** the moved original lives in the JXL's folder: a backup of that folder is its backup. A layout that searches that folder leaves it out while its JXL is there (with an INFO line); mode 7 with a subfolder never searches it. A photo of the classes C to F (no JXL) is the photo of a run that searches that folder: it is tried again there, with the same error as before. A layout that does not search it no longer tries it.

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

- **Every send is recorded.** The JXL's folder holds `jxlphoto_sent_originals.txt`: one line per original this toolkit copied there (its name, size, MD5, the photo it came from as a path relative to that folder, and the photo's place and bytes as its JXL names them), so a tree moved, copied elsewhere, or reached through a junction or a `subst` drive keeps its records. Any file name is recorded, one starting with `#` too. The line and the file's final name are written together, under a lock (`jxlphoto_sent_originals.txt.lock` beside it for an instant): two runs writing into one folder at once take turns. A lock that cannot be made at all (a folder or a read-only file at its name, a folder where files cannot be created) sends nothing there and says why at once. A file of that name that this toolkit did not write is never written over: nothing is sent into its folder (`original not sent: the record of sent originals could not be written`).
- **What a later run does with a file the record names** is decided at every run from the file system alone: whether its photo is there, and whether a file is at the output the run plans for it. Never from its bytes, never from the marks of a JXL, and nothing is kept between runs. Being left out never deletes, moves or overwrites anything.
  - **Its photo is there: it is never a photo of the run**, in every job and layout of the tree (another JXL folder name, mode 2 into one folder, modes 3, 5 and 8, a run over the JXL folder alone, the photo's folder excluded) and whatever its bytes. An untouched copy (the size recorded and its photo's date, 2 s apart at most) gets an INFO line, `Left out: ... the original of ... (the size recorded, and the date of ...)`. Any other gets a WARNING, `its size or date differ from the record (the photo saved again, this copy changed since, or another file put at its name)`, and is listed (`kept or refused by a safety rule`); it says the photo `is still there and is the photo the run converts` when this run takes the photo, and only `is still there` when it does not (its folder excluded, a run over the JXL folder alone, the copy given alone). The photo, when the run takes it, is converted as usual; when it was saved again, a `complete` run lists it `original not sent: an older original is already there`.
  - **A run given that one file** (a one-file run, `--mode 0` on the copy itself; a `--serve` job, as photo-backup sends): the same rule, so nothing is written and the exit code is 0. The WARNING then also says `it is the one file this run was given: no output is written for it, on purpose (not a failure)`, and the file is listed (`kept or refused by a safety rule`, *what was done* `left out of the run`) in the run's list, in `--summary-json` and in the serve answer's `not_perfect`, so a program can tell it from a failed conversion.
  - **Its photo is gone** (deleted by hand, or a deleting run archived a newer version): it is left out while a file is at the output this run plans for it (in the layout that sent it, the JXL beside it), with an INFO line when it has the size recorded and a WARNING otherwise, and listed. With nothing at that output (another layout, or its JXL deleted too) it is the photo now and is converted like any other; from the next run of that layout on, its JXL is there and it is left out.
  - **To have such a file treated as a photo, give it another name.** That is the one advice the run gives; under its new name it is a photo like any other.
  - **Known limit:** a copy whose photo was deleted (by hand, or moved by `--move-originals`) is not converted again by `--overwrite`, and a moved original edited where it is does not get its JXL made again (its JXL stays as it is); give it another name to convert it again.
  - A line of an older development build (`moved`), or a photo that is this very file under another name or cannot be told apart from it: as if nothing was sent.
- **A lost record** (deleted by hand, or a restore that does not bring it back): a file no record names, in the folder of its own JXL, with the same bytes as the one other photo of the run that maps to that JXL, is left out (`Left out: ... the same bytes as ...`). Any other shape stops with "Duplicate output destination" (exit 2), as without this option. It is the only change for a run that does not ask for the option: a TIFF put by hand beside its JXL with its photo's bytes. The wizard's plan compares sizes there, so a same-size file of other bytes is left out by the plan and stops the run.
- **When the photo gets a perfect JXL** (a later version that converts it, `--multipage-mode split` instead of `ignore`), the copy goes, but only while its source is there with the same bytes (read whole before it goes), so its removal loses nothing; `Removed ...` says so. A copy whose source is gone has become the original and is never removed this way.
- **Running again changes nothing**: a copy already there is "already there" (from the record, the size and the date; any difference compares the bytes), also in a deleting run that keeps the photo for another reason. No run reads a copy or its photo whole when nothing changed.
- **What the size and the date cannot see.** No file is read to decide, so three cases are told apart by their words only, never by what is done: in each one nothing is sent, converted, overwritten or deleted differently from the plain case.
  - **An edit of a copy that keeps its size and its date** (2 s apart at most; a retouch saved by a tool that keeps the file's date, as `exiftool -P` does) is taken for an untouched copy: the INFO line, not the WARNING, and not listed. The copy is still left out and never changed, and the photo converts as usual.
  - **Another version of the photo saved within 2 s of the copy's date, with the same size** (two exports of one camera's uncompressed TIFF are often the same size) is `ORIGINAL ALREADY THERE`, though the copy holds the earlier version. Nothing is sent over it, and the new version stays where it is. With dates more than 2 s apart the bytes are compared and the line is `original not sent: an older original is already there`. Before you clear a source folder by hand, compare the files yourself when you saved a photo again just after a run.
  - **A library copied by a tool that does not keep file dates** (some sync tools, an archive extracted without its dates): every untouched copy then has another date than its photo, so it gets the WARNING `its size or date differ from the record` at every run, and a `complete` run reads it and its photo whole to say `ORIGINAL ALREADY THERE` (it is the same bytes). Nothing else changes. To end it, copy the library again with a tool that keeps the dates (Explorer's copy, `robocopy` with its default `/COPY:DAT`), or give a copy the date of its photo once a `complete` run has said `ORIGINAL ALREADY THERE` for that photo (the bytes were compared); `--restamp-moved` does not help here (it rewrites the JXLs' record of their source, not a file's date).
- **A deleting run without `--delete-skipped`** keeps an up-to-date photo (`KEEP source (up to date: ...)`); when its JXL leaves something out, its original is still copied (copying deletes nothing), so an archive made before with `list` is completed by the next `complete` run.
- **The decoder and the transcoder's decode never write over a recorded original**, with `--overwrite`, `--no-overwrite-guard` and `--force-convert` too (`... is an original this toolkit sent there ... it is never written over`): decode into another folder.
- **A photo exported again after a move** (a new file at the source's place, other bytes) is the photo: its JXL is made again from it, but it is not sent nor moved while the older original is in the JXL's folder under that name (`original not sent: an older original is already there`, at every run). Give the older one another name to have the new one sent.
- **A record lost after a move** (in a layout that searches the JXL folder): the moved original becomes a plain file there, and the overwrite guard refuses the run that would write over its JXL; `--restamp-moved` heals it (the original's bytes are those its JXL names). A tree moved and then exported again: the guard refuses with its own remedies.
- **`--dry-run`** says `would copy the original to ...` (with `--move-originals`: `would move the original to ... (copied, checked, then the source deleted)`) in the list and writes nothing.

## What the run says

- A line per photo: `ORIGINAL COPIED | ...`, `ORIGINAL ALREADY THERE | ...` (INFO) or `ORIGINAL NOT SENT | ... | why` (WARNING), then `Originals sent to the destination: N copied, K already there, J not sent`. With `--move-originals`: `ORIGINAL MOVED | ...` (INFO) or `ORIGINAL COPIED, SOURCE KEPT | ... | why` (WARNING), and the summary line ends with `; M moved (their source deleted)`.
- The list's *what was done* names it: `JXL written, source kept; original copied to ...`, or `original moved to ... (copied, checked, then the source deleted)`.
- `--summary-json` adds `originals_copied`, `originals_there`, `originals_not_sent` and `originals_removed` (and `originals_would` in a dry run) when the run sends, and `originals_moved` only in a run with `--move-originals`. The wizard's summary adds one line.
- Exit codes do not change.

## If something goes wrong

- **Ctrl+C or a failure during a copy**: the temp file is removed and the source is untouched. A run killed during a copy can leave one temp file (`<id>_<name>.tmp`, at most the photo's size) in the destination folder. A later run that sends that photo, writes its output, or writes into or leaves a recorded original out of that folder, removes it once it is an hour old (also once the photo has moved); when no later run does -- the photo was sent to a folder outside the input, or, in mode 7 with a subfolder, its export folder is empty after the move and no run writes into that JXL folder again -- delete it by hand when no run is going: it is never a photo (its name ends in `.tmp`).
- **A destination that refuses the file, or a full disk**: the photo stays at the source and is listed `original not sent: ...`.

# Messages of the menu and the scripts: what you see, why, and what to do

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

*This page is about the menu and the scripts. Using the window? See [When something goes wrong](troubleshooting.md).*

Something looked strange: a viewer, a colour, a refused file, a message at the start of a run. The messages in `this type` are those of the menu and the scripts. Each entry gives the symptom in bold, the cause, and what to do. The settings named here, with their defaults, are in [settings.md](settings.md); the rules behind the refusals are in [behavior_and_limitations.md](behavior_and_limitations.md). If the Windows program does not start: [the window's page](troubleshooting.md#the-program-does-not-start).

**On this page:** [Viewers](#viewers) · [Colours](#colours-look-wrong) · [A file was refused](#a-file-was-refused) · [A file was kept](#a-file-was-kept) · [Metadata differences](#metadata-check-n-differences-in-the-log) · [Errors at the start](#errors-at-the-start-of-a-run) · [Stuck or slow](#a-run-seems-stuck-or-slow) · [Skipped](#skipped-when-you-wanted-it-redone) · [JPEG archives](#jpeg-archives) · [Installation](#installation)

## Viewers

Most viewer surprises are not data loss: the file is right and the viewer reads it differently.

Why a plain `cjxl` file fails in some of them, and what jxl-photo writes instead. cjxl compresses the EXIF and XMP it copies (`brob` boxes); some viewers cannot read that. jxl-photo writes the EXIF and XMP as **plain boxes, the Exif first, before the image data** in every script, and it can add a small thumbnail box for Windows Explorer. The original ICC profile also travels in the XMP, so a decode gives it back exactly ([what is written](metadata_written.md#the-fields-at-a-glance)).

| Viewer | What you see | Why |
|---|---|---|
| **Windows Explorer** | Thumbnails are slow (about 1.5 s for a 24 MP file, whatever the distance) and not colour-managed: ProPhoto and Adobe RGB images look washed out. Once made they come from Windows' thumbnail cache | Limitation of Microsoft's JXL WIC codec, which decodes the whole image |
| **IrfanView** | Shows a JXL's EXIF only from a plain `Exif` box near the start of the file; otherwise only the file name, or nothing | See "IrfanView shows no EXIF" below |
| **IrfanView, XnView MP** | A wide-gamut JXL may look slightly muted on a calibrated monitor | Viewer rendering: the file keeps the full gamut |
| **XnView MP** | `Color Profile: sRGB` for a lossy JXL, whatever the real space | The label is wrong, not the colours |

For reliable EXIF and colour, use **XnView MP** or **digiKam**. If an image looks *heavily* desaturated, that is not a viewer quirk: it is a real problem, please report it.

**Explorer thumbnails are slow, or washed out.**
Explorer asks Microsoft's codec to decode the whole file for every thumbnail and does not manage colour. In the window, *Settings*, *Programs*, *Small pictures of JXLs in Explorer* turns on a better way. [jxl-thumb](https://github.com/rsilvabr/jxl-thumb) replaces the thumbnail handler (and with it the preview pane): about 40 times faster thumbnails on 25 to 45 MP masters (the preview pane about 14 times), converted to sRGB. A **lossless** JXL has no small preview inside, so even jxl-thumb decodes the whole file (about 1.8 s per 45 MP photo on a hard disk). The encoder therefore stores a 768 px thumbnail inside lossless outputs, and inside every output when jxl-thumb is installed (`EXPLORER_THUMBNAIL`, default: `"auto"`); jxl-thumb 0.2.0 and later shows it in about 2 ms. For files that already exist, menu 6 of `jxl_photo.py` adds it without re-encoding ([details](README_jxl_tiff_encoder.md#explorer-thumbnails-explorer_thumbnail---explorer-thumbnail)). What the thumbnail box can reveal after an edit: [known limits](behavior_and_limitations.md#known-limits-by-design).

**IrfanView shows no EXIF for a JXL.**
Most often the EXIF is in the file (ExifTool, XnView MP and digiKam read it), in a place IrfanView does not read: it takes a plain `Exif` box with offset 0 that begins in about the first 1,000 bytes. cjxl and ffmpeg compress the EXIF, ImageMagick writes an offset, ExifTool puts it behind the image. **Menu 6 puts it right for a JXL of any program**, without re-encoding ([what it does](README_jxl_recompressor.md#explorer-thumbnails-for-existing-files---refresh-explorer-thumbnails)); a JPEG kept inside a JXL has menu 7. A JXL whose maker put no EXIF in it (darktable's command line, for one) has none to show.

JXLs made from a JPEG: IrfanView cannot read a Brotli-compressed `brob` box. The transcoder writes plain boxes with the Exif first (`COMPRESS_METADATA_BOXES`, default: `False`), so a file from this version shows its EXIF. Compressing would save little: a median of 2.3 KB per photo, 0.19 % over 23 varied JPEGs (0.03 % to 0.6 % on camera JPEGs of several MB); if you want it anyway, `--compress-metadata`. Files from older versions: a JPEG archive written before v2.19.2 (compressed EXIF) is put right by menu 7 or `--repair-jbrd`; a TIFF master written by v2.17.0 to v2.19.0 (the Exif behind a long XMP) by menu 6 ([the transcoder's note](README_jxl_jpeg_transcoder.md#irfanview-and-the-exif)). A TIFF to JXL master shows its EXIF from the start.

**XnView MP says the colour profile is sRGB for a lossy JXL.**
It is a display error in XnView's properties panel, not a conversion. A lossy JXL signals the original colour space as compact numeric primaries rather than an ICC blob; XnView reads the blob field, finds nothing and shows "sRGB" as a fallback label. The colours are right in every conforming viewer. To check, run `jxlinfo photo.jxl` and read the white point and the red primary: ProPhoto has a D50 white point (x about 0.3457) and a red primary near x 0.7347, sRGB has D65 (x about 0.3127) and red at x 0.6400 ([how JXL stores colour](jxl_color_internals.md)).

**Lightroom Classic does not open a decoded 16-bit TIFF.**
Reported for Lightroom Classic 15.3 to 15.4.1 with 16-bit TIFFs compressed with Deflate (the decoder's default, `TIFF_COMPRESSION = "zip"`); not checked with this toolkit's files. If it happens, decode again with `--compression lzw` (or `none`): the pixels and the metadata are the same.

**IrfanView shows wrong colours on a calibrated monitor.**
This was reported to IrfanView's developer and fixed in an updated JXL plugin; download the latest plugin from IrfanView's site. With the old plugin a lossless JXL (which embeds the profile as a blob) was colour-managed twice on a calibrated system, while a lossy one looked right. The files are correct: check them in XnView MP, GIMP, darktable or a browser, or use lossy at `d=0.1` (an imperceptible difference) until the plugin is updated.

## Colours look wrong

Golden rule: test with one photo or a small batch. Encode it, decode it back, compare with the original. If the round trip matches, any difference you see in a viewer is how that viewer renders the file.

**The colours differ after a round trip.**
Check in this order:

```powershell
exiftool -XMP-dc:Relation photo.jxl | findstr "jxlphoto-iccprofile:"   # the ICC copy is there
exiftool -ICC_Profile original.tif roundtrip.tif                        # "Binary data 940 bytes": the same on both
exiftool -ProfileDescription original.tif roundtrip.tif                 # same description
```

If the token is missing, the master was written without the ICC copy (`EMBED_ICC_IN_JXL`, default: `True`, never changed by the settings file) or by a version before v2.19.0, which kept it elsewhere ([the ICC copy](metadata_written.md#the-icc-copy-jxlphoto-iccprofile)). A file written by v2.19.0 or later decoded with v2.18.x or older loses the exact profile: decode with the version that wrote it, or newer.

**A wide-gamut JXL looks slightly muted in IrfanView or XnView MP.**
Comparable to viewing an Adobe RGB file next to the same file converted to sRGB on an Adobe RGB monitor: the most vibrant colours are dulled, because these viewers appear to render JXL through a narrower gamut path. The file holds the full data. To confirm, decode it with `jxl_tiff_decoder.py` and open the TIFF in a colour-aware editor (Capture One, Photoshop, NX Studio): the colours are vibrant again. A colour-managed browser such as Firefox or Waterfox may also show the full gamut. If the picture looks *heavily* desaturated, as if ProPhoto were treated as sRGB, that is not this: report it.

**A scanner or table-curve profile looks wrong in a viewer, but the decoded TIFF is right.**
Profiles whose tone curve is a table (eciRGB v2, scanner profiles) have no native JXL form; the encoder's `cautious` strategy encodes such a JXL tagged sRGB and keeps the real profile in the XMP. The JXL then shows other colours in a viewer, and the TIFF decoded from it is right: treat the JXL as the container and the TIFF as the image ([why](behavior_and_limitations.md#scans-and-colour-profiles)).

**A warning `cjxl refused the page's ICC profile ...; encoding again without it`.**
In a lossless encode cjxl could not take the page's profile (a cut profile, a CMYK or Lab profile on RGB pixels, a header illuminant far from D50). The page is encoded again without it: the pixels are exact, the profile travels in the XMP, and the decoded TIFF gets it back. A viewer shows the JXL itself as sRGB, as above. Nothing to do ([what the encoder does with the profile](README_jxl_tiff_encoder.md#what-the-encoder-does-with-the-profile)).

## A file was refused

A refusal protects a file that could be the only copy. The log line says which rule; the usual ones:

**"its provenance markers could not be read", or an output that "names another source".**
Every output records the path of the file that made it. A refusal because of another path usually means the folder was renamed or moved, or a different photo with the same name now lands on that output. The first needs `--restamp-moved` once (menu 5 of `jxl_photo.py`), or the guard off if you never delete with the toolkit; "could not be read" means ExifTool could not read the record (a busy disk, a locked file, a damaged XMP packet): re-run when the disk is quiet. [Renamed folders and the overwrite guard](behavior_and_limitations.md#renamed-folders-and-the-overwrite-guard).

**`REFUSING N file(s): each TIFF holds less than the JXL it would replace`, or `this source is a resized, sharpened or colour-converted copy made from a JXL`.**
A copy made from a JXL sits where the original was, and encoding it would leave the smaller copy as the only one. The JXL and the copy both stay, the other files are converted, and every run says it again (exit 1) until the copy is moved, renamed or deleted. Only needed it for another program: delete it or keep it in another folder. Edited it: rename it, or decode again at full quality and edit that one. [A copy made from a JXL never replaces it](behavior_and_limitations.md#a-copy-made-from-a-jxl-never-replaces-it).

**`NOT ARCHIVED: N TIFF(s) whose JXL name is taken by another photo`** (also `NOT CONVERTED`, `NOT DECODED`).
The output that is there names another capture time than your file, was made from another kind of file, or records another folder and was made from another picture. Both files stay, nothing is deleted. It is one of these:
- **Another photo of the same name** (a roll that starts again at 0001, a second body, a TIFF saved where an older one was archived and deleted). Give your file another name, or move the old output to another folder.
- **`it is not what ... was made from, nor the same picture`:** two rolls or two recipes of one shot in one output folder, or your file edited since with its old date kept. The same way out: another name for your file, or the old output into another folder.
- **A numbered series exported again under other numbers** (`Event_001`, `Event_002`, one photo added in front): every name now holds its neighbour. Move the old JXLs of that folder to another one first, then run; delete them when the new ones are there.
- **The same photo, its time changed or corrected in the TIFF** (a corrected clock, a roll dated again, the old file date kept): run **that file alone** with `--overwrite` in place of `--sync` (its path in place of the folder's; modes 6 and 7 take no file: move the old JXL to another folder and run again). Not the whole folder: `--overwrite` makes every JXL there again, also that of an older scan nobody asked about. If it was cropped, straightened, turned, corrected for the lens or scanned again as well, move the old JXL to another folder instead.
- **The same photo, its time changed in the JXL:** change it in the TIFF too. `--overwrite` would put the old time back.
- **A JPEG or PNG of the same shot** was converted first (`foto.jpg` beside `foto.tif`): rename one of the two.
- **Scans** (the line says that one of the two or neither names a capture time, or that no camera wrote it, or that the JXL there was made by a run that deletes its originals, and that the file there `can be the only copy of its photo`): your file is not proven to be the photo the output holds. It is another photo of that name, or the same one edited, cropped or scanned again since ([what proves it](behavior_and_limitations.md#what-proves-that-an-output-is-this-photos)). Give the file another name, or move the old output to another folder; both photos are then kept. Only if the older photo may go: `--undated-other-scene replace` (not where the two files name two different times).
- **A copy** (an sRGB JXL, a JPEG or PNG export) whose master's time was changed with its date kept: `--overwrite` makes the copy again.

This stays so at every run, with exit code 1, until one of the two files is moved or renamed; it is counted under its own name in the summary, not among the errors ([the rule](behavior_and_limitations.md#another-photo-of-the-same-name)).

**`a part of the picture is not the same (its worst part ... dB ...)`.**
The decoded JXL is the picture, but for one part of 64 x 64 pixels or more: a fault of the memory, the codec or a driver while it was encoded. The source stays, and the next run encodes it again. If the same file fails every time, look at the picture: a part full of pixel-sized colour detail (a screen photographed very sharply) can fail although it is right. Then encode that file with `--distance 0` (the line names the flag for a film scan or an 8-bit TIFF).

**`the source changed while it was being encoded`, `the TIFF changed after this run looked at it`.**
The photo was saved again (an export running at the same time) while the run read it. Nothing was archived for it and nothing was deleted; run again.

**The decoder says `refusing to overwrite photo.tif` (no `jxlphoto-src` marker).**
`photo.tif` is an original, not a decode: the encoder leaves it beside `photo.jxl`, and the JXL is newer. The TIFF and its JXL are left as they are. Decode into another folder (`--mode 1` or `3`), or pass `--overwrite` if replacing the TIFF is what you want (never with a delete). [The decoder's page](README_jxl_tiff_decoder.md#original-tiff-masters-are-never-overwritten).

**`this TIFF was EDITED after this tool decoded it`, or the same for a JPEG or PNG export.**
You retouched a file the toolkit wrote, and a re-run would replace your edit. It is refused. `--overwrite` replaces it and says so in a warning ([decode](README_jxl_tiff_decoder.md#a-decode-you-edited-afterwards-is-not-decoded-over), [export](README_jxl_jpeg_transcoder.md#an-export-you-edited-is-not-written-over)). A metadata-only edit does not count.

**A JPEG or PNG beside the master is not replaced by `--sync`.**
A lossy JXL to JPEG or PNG run refuses a file with no `jxlphoto-src` marker: it is not a file the tool converted, typically the camera's own JPEG. `--overwrite` replaces it.

**`its picture data does not match its integrity record (changed or damaged since, or the record is)`.**
The JXL's codestream is not the one its integrity record (`jxlphoto-codesum`) names. Nothing was decoded from it, it was not replaced, and nothing was deleted on its word. The causes: a bit changed on the disk, in the picture or in the record (take the file from a backup; its source, if the run had one, was kept); or the file was written by a version before v2.31.1, or by an editor that keeps the XMP, from a master that carried a record, and it inherited that record. For the last case only, once you have looked at the picture, remove the record: `exiftool -overwrite_original "-XMP-dc:Relation-=jxlphoto-codesum:<hex>" file.jxl` (`exiftool -XMP-dc:Relation file.jxl` lists the value). Copy the file first, and do this on a local disk. In a JXL made from a JPEG any edit with ExifTool rebuilds the maker note: a preview in it can be lost. The next run counts the file among those with no integrity record and uses it as before; if the error stays, the value removed was not the one the file carries. `could not be checked against its integrity record` means the file could not be read whole (locked by another program, cut short): re-run when nothing holds it. [The record](behavior_and_limitations.md#a-jxl-changed-since-it-was-written-is-an-error-never-decoded-replaced-or-deleted-on-its-word).

**`Duplicate output destination`, then `Aborting: multiple inputs map to the same output file`.**
Two sources would write the same file (the same name in two folders in a flattening mode, two manifest rows on one folder). Nothing is written. Use a mode that keeps the tree, or separate output folders: [two files on one output](modes.md#two-files-on-one-output).

**Exit code 2 with `--no-overwrite-guard` and a delete.**
The two are refused together by design. Delete in a run with the guard on.

**`libjxl 0.11.2 would turn this photo`.**
The recompressor runs with a libjxl before 0.12, and the JXL keeps its photo turned (most often a JPEG from a phone or an upright camera). That libjxl would write the copy lying on its side. Use libjxl 0.12 or newer for copies: `py jxl_photo.py setup`. Resized copies and copies with another profile are right with both.

**`libjxl 0.11.2 would lose this photo's colours`.**
The same, for a lossy JXL that holds its colour profile whole (a scanner's, or one with table curves). Nothing was made from it and the file stays. libjxl 0.12 and newer leave such a file as it is: its copy is the same file.

A dry run does not foretell either of the two: it lists the photo as one it would convert.

## A file was kept

A source that is kept is not an error: the delete gate did not have the proof it needs. The line says `KEEP` or `KEPT` and the reason. Every kept source is also named again at the end of the run, in the block `Not a perfect JXL (N):` (by class, with its reason), in the file `jxlphoto_not_perfect.txt` of its destination folder, and in the wizard's summary of a folder list. [The list of imperfect outputs](guide_delete_safely.md#the-list-of-imperfect-outputs).

**A TIFF was not deleted after `--delete-source`.**
The usual reasons: its JXL is above `MASTER_MAX_DISTANCE` (0.1), a page was dropped, the TIFF has layers, a private tag too large to carry or a camera maker note ExifTool cannot read, the round-trip check failed, or the TIFF changed during the run. [What each conversion proves, and what is never deleted](guide_delete_safely.md#what-each-conversion-proves-before-it-deletes).

**A TIFF in my JXL folder** (`_EXPORT\16B_JXL\DSC_0412.tif` beside `DSC_0412.jxl`).
It is the original of a photo whose JXL is not perfect (layers, pages, private data; or no JXL at all), sent there by `--on-imperfect complete` or `all` (the wizard's *Imperfect photos*): copied, or moved by `--move-originals` (the wizard's `[m]`), in which case it is the only copy of that photo now. `jxlphoto_sent_originals.txt` in that folder names it, and `jxlphoto_not_perfect.txt` says why. Later runs leave it out of their sources while its JXL is there; keep it with its JXL (a backup of the folder is its backup). To have it converted as a photo, give it another name. A re-export of the same photo is converted but not sent while it is there (`original not sent: an older original is already there`). [The complete destination](guide_complete_destination.md).

**A source was kept with `ORIGINAL COPIED, SOURCE KEPT`** (`--move-originals`).
The copy is there; the source stays because one check before its delete said no or could not tell: the line gives the reason (its JXL not proven by this run, `--delete-skipped` missing for a photo whose JXL already existed, a pixel check that failed, a file open in another program, the record's lock busy). Nothing is lost; the next moving run (with `--delete-skipped`) moves it once the reason is gone. [Copied or moved](guide_complete_destination.md#copied-or-moved).

**`... bytes after its picture, and a lossless archive holds at most 4,260,096: not supported`.**
A Motion Photo with a long video (or other data) after its picture: the JXL format has no room for it, with any version of libjxl. Nothing was written and the JPEG stays; every run says it again (exit 1). Keep the JPEG, or let `--on-imperfect complete` send it beside the JXLs. [Phone photos](guide_jpeg_archive.md#phone-photos).

**A JPEG was not deleted.**
A JPEG with an HDR gain map, a Motion Photo or data after the picture is kept after a lossy conversion (the JXL does not hold that part). A lossless archive is kept until the rebuilt JPEG matches its `checksums.md5` line in the same run. [What is never deleted](guide_delete_safely.md#what-is-never-deleted).

**A source was kept because its output "leaves metadata out".**
The metadata check found something the output cannot hold (the line names it; see the next section). The output is written and usable; the source stays so that nothing is lost. Delete it yourself if you do not need what is named.

**"the pixel check failed" (transcoder).**
Every JXL the transcoder encodes from the pixels of a JPEG or PNG is decoded and compared with its source in every run, with or without a delete. One below its PSNR floor (`VERIFY_LOSSY_MIN_PSNR`, 25 dB, or 18 dB above distance 1), with a part that is not the same, or of another brightness is not a copy of that picture: the file is an `ERROR` (exit 1), its JPEG or PNG stays, and the JXL is kept for a look as `<name>_jxlphoto-error.jxl`, never under its final name, so the next run converts the source again. A lower `--distance` gives a closer JXL. A picture that cannot be compared (a CMYK JPEG, a lossy ICC profile) is a warning, `Pixels not compared`, and is listed; its JXL is written.

**A JXL was not deleted after a decode.**
A JPEG or 8-bit PNG made from a JXL never deletes it; neither does a float, animated or deeper-than-16-bit JXL, a reduced decode (`--depth 8`, `--matrix`, a later page whose maker note could not come back: `jxlphoto-reduced:exif`), or one page of a multi-page TIFF decoded to PNG. [Deleting](behavior_and_limitations.md#deleting).

## "metadata check: N difference(s)" in the log

A conversion compares the file it wrote with its source, tag by tag (EXIF, XMP, IPTC, the maker note, the ICC profile, the TIFF tags it carries), and says how many differences it found. Each difference gets one of three verdicts:

- **Expected**: what the conversion changes on purpose (the toolkit's own marks, the orientation of a JPEG turned upright, the sizes of a resized copy). Nothing is said beyond the count.
- **Left out**: what the output cannot hold (a JPEG's comment segment, a private TIFF tag over the tag box's limit, an XMP the copy had to take field by field, a camera's EXIF that cannot be read tag by tag, an EXIF too large for a JPEG, a camera maker note ExifTool cannot read, pages `--multipage-mode ignore` leaves out). One warning per file:

  ```
  >Metadata left out | DSC_0412.jxl | JPEG segment COM comment (36 bytes) lost (a JPEG segment a pixel re-encode does not carry ...) -- the source is kept (neither deleted nor replaced)
  ```

  The output is written; its source is never deleted for it, and a recompression in place keeps the original (`REPLACE HELD, source kept`, `GROUP HELD IN PLACE`). The delete line says it: `KEEP source (its JXL leaves metadata out: ...)`, `KEEP (its output leaves metadata out: ...)`, `KEPT ... the TIFF leaves metadata out`. For an output a run found already there (`--delete-skipped`) the reason reads `metadata left out: ...` or `metadata unexpected: ...` after the output's name.
- **Unexpected**: anything else. It is an `ERROR` for that file, nothing takes its final name, the source stays, and the run ends with exit 1:

  ```
  ERROR | DSC_0416.tif | metadata check: 1 unexpected difference(s) from the source (tiff->jxl): ExifIFD 33434 changed (type 5 x1 ["10/2500"] -> type 5 x1 ["1/250"])
  ```

  Please report it, with the file if you can: it most likely means the toolkit copied something wrong. An output an earlier run wrote (`--delete-skipped`) is judged the same way, but only keeps its source: it is not this run's error. An output an older version wrote, before that route wrote the EXIF as stored, is not held back for what that version's ExifTool copy changed without changing a value (the tags ExifTool calls mandatory, a fraction written with other numbers for the same value, a SHORT for a LONG, a GPS position written in seconds, a text without its trailing spaces); anything else, a tag lost included, keeps its source.

  A maker note of the source's size must hold the same bytes, apart from the offsets that moved with it; a note ExifTool rebuilt (another size) is judged by ExifTool's reading of both, which does not see every byte of it.

The end of the run counts them: `Metadata: 2 file(s) with something left out, 0 with an unexpected difference` (also in `--summary-json`: `metadata_left_out`, `metadata_unexpected`). The log file's DEBUG lines name each difference. `could not run` means the check itself failed: that is an unexpected difference too (the file's error), since nothing then proves the output whole.

An ExifTool older than 12.71 adds the EXIF tags it calls mandatory to every block it writes: the run warns once at its start, and those tags are "left out" differences (sources kept) until ExifTool is updated (`jxl_photo.py setup`).

Not every conversion has the line: a lossless JPEG archive (its JPEG comes back bit for bit, checked otherwise), an encode with `--strip`, a decode in `none` mode, or a file whose metadata copy already failed (an error of its own).

## Errors at the start of a run

These stop a run before the first file (exit code 2, nothing touched) and say why on screen.

**`the temp folder has a '%' in its path`.**
ExifTool reads a `%` in a file name as a format code. Set `TEMP_DIR` at the top of the script (or the TEMP and TMP variables) to a folder without a `%`. Photos in folders with a `%` are fine.

**`the TMP variable is N characters long`.**
On Windows, a process whose TMP is 261 characters or longer hangs when it starts another program. Point TMP and TEMP to a shorter folder. A temp folder of 233 to 260 characters only gives a warning when ImageMagick is on the PATH.

**`... is inside the input folder`.**
The staging folder (`--staging`, `TEMP2_DIR`) or `TEMP_DIR` is inside the folder being converted: what a stopped run leaves there would be taken as a source by the next run. Choose a folder outside the input.

**`cjxl not found in PATH`, `exiftool not found in PATH`.**
The tool is missing or its folder is not on PATH (exit code 1), and none was chosen in the setup. [Installation](#installation). The wizard's first line shows what it found, and `py jxl_photo.py setup --check` diagnoses the PATH without writing anything.

**`..., chosen in jxl-photo, is not in ... any more`, `does not run`, `was chosen as libjxl ... and holds ... now`.**
You chose [which programs jxl-photo runs](install.md#which-programs-jxl-photo-runs), and that copy is not there, does not start, or was replaced by another version. Nothing was started, and the PATH's copy is not taken in its place. Connect the disk, or run `py jxl_photo.py setup` and choose again (`[c]`; "as it comes" is the PATH). A replaced libjxl is added again with `[a]`. An ExifTool or ImageMagick updated in its own folder runs, with a warning until the setup has seen it.

**`... the file that says which programs jxl-photo runs, cannot be used`.**
`.jxl_photo_programs.json` is damaged, or written by a newer version. The setup offers a new, empty list and keeps the old file as `.bak`. The same line comes when `JXLPHOTO_PROGRAMS` names a file that does not exist.

**`... can be used for masters only`.**
The file was edited by hand: libjxl 0.11 cannot be chosen for everything. Choose it for masters in the setup.

**`jxl_photo_common.py is missing next to ...` or `is version ...`.**
Files of two releases were mixed, or only some were copied. Keep the five scripts and `jxl_photo_common.py` of one release together in one folder.

**A usage error after `script INPUT --mode 2 OUTPUT`.**
Python before 3.12.7 does not take the output folder after an option. Write `script INPUT OUTPUT --mode 2`, or update Python ([which Python](install.md#which-python)).

## A run seems stuck or slow

**In the window: the computer is slow while photos are converted.**
Choose *Light* under *How much of the computer to use*, also while it runs. If you want it done sooner instead, choose *Maximum* ([what each is like](window_convert.md#how-much-of-the-computer-to-use)).

**In the window: a photo does not end after *Stop*.**
A program it uses may hang. *Stop now*, in the place of *Stop*, ends it at once. The next run makes that photo.

**Nothing happens for minutes after the run starts.**
Before the first file the script plans the whole run: it reads each source's record, checks existing outputs and, for JXLs, looks for a `jbrd` box. On a hard disk this costs about 0.15 to 0.25 s per file, so a folder of 3 000 files can plan for 10 minutes or more. The log counts the records as it goes with an estimate of the time left ([the recompressor's note](README_jxl_recompressor.md#planning-takes-a-while-on-a-hard-disk)). It is not stuck while those lines advance.

**The wizard stopped a script with `No output for N min`.**
The wrapper stops a script that prints nothing for `child_idle_timeout_minutes` (default: `60`, at least `5`, set in the wrapper's configuration file while the wrapper is closed). Raise it only for a single file or batch slower than that (a huge drum scan at a high effort, a very slow network share).

**`another program holds the new TIFF`.**
A virus scanner, an indexer or a viewer kept the TIFF the decoder was still writing open for more than two seconds. Nothing is lost: the JXL stays, and the next run decodes it.

**A file is an error with `timeout`.**
One tool call took longer than its limit: `CJXL_TIMEOUT` (default: `900` seconds; `CODEC_TIMEOUT` in the transcoder, `DJXL_TIMEOUT` in the decoder) and `EXIFTOOL_TIMEOUT`. The file is an error and nothing is deleted; run it again, with fewer workers if the machine was short of memory, or raise the setting for a very large file. ExifTool's planning reads have their own limits (`EXIFTOOL_BATCH_STALL`, `EXIFTOOL_BATCH_TIMEOUT`).

**The run is slower than expected.**
Effort is the biggest lever, then workers and where the staging folder lives. Checks cost little unless the run deletes: [what can be turned off, and the risk](speed_and_checks.md#what-is-worth-changing).

## Skipped when you wanted it redone

**`SKIP (exists)` or `SKIP (up to date)`.**
The output exists. `SKIP (up to date)` in sync mode means it is newer than the source. `--overwrite` redoes everything; `--sync` redoes what is newer. The TIFF encoder and decoder default to sync, the JPEG transcoder to skipping existing outputs. The run looks at the name, the date, the capture time and the path the output records. A scan without a capture time, saved under the path of an older one, can still be another photo, and so can a second recipe of the same shot: give each roll its own folder, each recipe its own name.

**I changed the distance or the effort and nothing was redone.**
A master follows its TIFF, not the settings: a new distance applies to new TIFFs, and to existing ones only with `--overwrite`. A JXL copy made by the recompressor is redone when its recipe changes. [What a re-run redoes](behavior_and_limitations.md#what-a-re-run-redoes).

**A copy was made again when I changed nothing in it.**
Its master is newer, or its recipe (colour, size, sharpening, distance or quality) changed. After a rebuild of the masters, every copy is redone once.

## JPEG archives

**`cjxl did not transcode it losslessly` on a `.jpg`.**
The file is not a JPEG that cjxl can rebuild bit for bit, usually another format with a `.jpg` name (a PNG saved as `.jpg`). No JXL is written and the file is kept. Rename it to its real extension, or use `--force-convert` to encode its pixels at the distance you choose. A real JPEG that cjxl cannot transcode (CMYK, arithmetic coding) fails in cjxl itself.

**`MD5 FAIL` on decode.**
The JXL was modified after encoding, or it was not made by the lossless transcode (a JXL from another program has no such proof). The recovered JPEG does not match the stored checksum, so it is deleted and the JXL kept.

**`REBUILDS ANOTHER JPEG` or `COULD NOT BE READ` from `--repair-jbrd` (menu 7).**
The archive does not give back its JPEG (an archive written by v2.0.0 to v2.0.3, which carried marks that break the rebuild), or the file could not be opened (locked by another program). Both are errors. Run `--repair-jbrd` once more after closing the other program; the audit tells which files need it ([the transcoder's page](README_jxl_jpeg_transcoder.md#repairing-broken-jpeg-reconstruction---repair-jbrd)).

**`NOT KNOWN whether its JPEG comes back` from `--repair-jbrd` (menu 7).**
djxl or ExifTool gave no answer, or djxl gave two different ones. Nothing was written, and that says nothing against the file. Close programs that use much memory and run the check again. If the same files get different answers again, test the computer's memory.

**`A leftover of a run that was ended, and its JXL is not there`.**
A run was cut off (a cable pulled, a power cut), and the photo may now have only the name `<id>_<name>.jxl.tmp`. No run removes it. Copy it, give the copy the ending `.jxl` and look at it. `An unfinished file of a run that was ended stays there` is harmless: a run was ended while it wrote that file, and the run that makes the photo removes it.

**An archive was not deleted after a decode.**
Its JPEG is deleted only when the recovered JPEG matched the archive's `checksums.md5` line in that run. An archive with no line is kept: [JPEG archives](guide_jpeg_archive.md#get-the-original-jpeg-back).

## Installation

The installation steps, the PATH setup and the table of install problems (`cjxl` not recognized, `exiftool` returns nothing, `ModuleNotFoundError`, the setup's `NOT_AN_EXE` and `PYTHON_FOLDER_COPY` findings) are in [install.md](install.md#troubleshooting).

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

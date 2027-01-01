# Upgrading

← [JXL Photo](../README.md) · [All pages](README.md)

Most releases need nothing from you: same pixels, same colour profiles, same
metadata, same command lines. This page lists the few that changed what an
existing command line does, or that found something worth checking in
archives an earlier version wrote. Newest first; skip everything older than
the version you are coming from.

Per-release notes: [version_history.md](developers/version_history.md) and the
[GitHub releases](https://github.com/rsilvabr/jxl-photo/releases).

---

## v3.0.0-beta2 (from v3.0.0-beta1 or v2.31.3): more is asked before a JXL is written over

Nothing to make again, and nothing to do for most libraries. The six scripts belong
together: copy all of them. If you used *Free up space* in v3.0.0-beta1 and gave that photo
folder a new name since, read
[this](known_issues.md#after-free-up-space-and-a-new-name-for-the-folder-an-edited-photo-could-replace-the-originals-jxl--v300-beta1)
first. What an existing command line may do differently:

- **A photo that was skipped can be named now, with exit code 1.** Two folders whose files have
  the same names, converted into one folder: the second photo had no JXL, and nothing said so.
  Give it another name, or that folder an output of its own
  ([how it is found](behavior_and_limitations.md#whose-file-is-that-before-a-photo-is-skipped)).
  A renamed folder stays exit code 0, with one line.
- **An edited scan can be refused, with exit code 1,** where its JXL can be the only copy of an
  older photo: after a run that deleted its original (JXLs made from this version on), or after
  *Free up space*. Both files stay. Give the edited one another name
  ([what goes through](behavior_and_limitations.md#another-photo-of-the-same-name)).
- **`--new-export replace` replaces nothing where ten or more JXLs, and over half of them, would
  be replaced at once.** They are named, exit code 1. If you did export them all again, run it
  once by hand with `--new-export-yes` and the number it named
  ([the rule](behavior_and_limitations.md#a-jpeg-exported-again)).
- **Folders named `OLD_TIFFs`, `OLD_TIFF` and `OLD_PADDED` are passed over,** and files that
  tiff-workflow did not finish: they are its kept originals, no photos of their own. One line
  says how many. If you have photos of your own in a folder of such a name, give that folder
  itself as the input, or give it another name
  ([the rule](modes.md#folders-and-files-of-tiff-workflow)). JXLs that earlier versions made of
  them stay (`16B_JXL\OLD_TIFFs` and the same folder of the copies), and no new copies are made
  of them. You can delete these folders of JXLs by hand once the photo's own JXL is there.
- **Modes 6 and 7 no longer go through links** (junctions, a disk mounted in a folder; a folder
  that is a symbolic link was never entered, and is named now). Without links nothing is different. With links a run names each one, converts everything
  else, and ends with exit code 1 while photos stay out ([the rule](modes.md#modes-6-and-7)):
  - *A year, an event, `_EXPORT` or a folder in it is a link to another disk:* its photos are no
    longer converted with the library. Give the link itself as the input of a run of its own,
    `D:\Photos\2019`, not the place it leads to: the JXLs record the path. Nothing is made again.
    That run deletes and replaces there as before, if you ask for it.
  - *`16B_JXL` is a link:* nothing is written behind a link, so in these two modes such a library
    can't be converted. The JXLs that are there stay as they are. Put an ordinary folder in
    its place, or use another mode.
  - *A folder of links into export folders, such as `Best`:* nothing to do. Photos that such a link
    hid until now are converted where they lie, and a run that deletes its sources takes their
    originals like all others.
  - *`_EXPORT\TIFF16` is a link to TIFFs elsewhere in the library, in no export folder:* they are
    no longer converted, and the run ends with 0, for the link leads into the input. Put an
    ordinary folder there, or run the link itself.
  - *An event stands in the library twice, once as a link that was met first,* such as `0 best` to
    `Fair`: JXLs made until now note the link's name. They are up to date as before. Run menu 5
    (records of moved folders) once, before you export one of these photos again. A photo exported
    again earlier than that is refused, and menu 5 leaves its record alone: move its older JXL to
    another folder, and it is made anew.
  - *A link you want left out* no longer ends a run with 1 when its command line has
    `--link leave "<link>" "<place>"`, or `--links` with a file that says so.
  - *A folder list* no longer refuses a line for `D:\Photos` beside one for the link `D:\Photos\2019`:
    they share no photo now. The line for `D:\Photos` still names the link and ends with 1 until
    the link is left out.
  - *In the menu,* a folder that you typed by way of a link keeps that way in these two modes,
    unless only the place behind it lies in an export folder.
    Before, the menu gave the place behind it to the script. If you always typed such a link, its
    JXLs note that other place: they are up to date as before, and here too menu 5 is to be run
    once before a photo is exported again.
- **`--provenance adopt` refuses more:** a lossy JXL has to hold the picture in every part of it.
- **Menu 6 begins with another answer.** Enter puts only the camera data in order; small pictures
  are answer 2. `--refresh-explorer-thumbnails` without the menu makes them as before.

---

## v3.0.0-beta1, the Windows program (from jxl-photo-exe)

Scheduled tasks, `.bat` files and other programs that call `jxl-photo.exe` need no
change: it still answers all its commands. What is different:

- **A double-click opens the window.** The menu is `jxl-photo-cui.exe`, beside it. Your
  presets and settings are where they were, in your user folder.
- **Update an old folder from the inside:** copy what is *in* the new folder `jxl-photo`
  over what is in your old one, so that `jxl-photo.exe` replaces `jxl-photo.exe`. Unzipped
  into it, the new one only lies inside, and your tasks go on with the old program.
- **A shortcut or a task that runs a command shows no console** on Windows 11 24H2 and
  later. To watch it or to answer it, name `jxl-photo-cui.exe` there.
- **A Python script of your own in the folder `scripts`** is no longer run by
  `jxl-photo.exe`: it is refused, with a sentence and an exit code. Start it with a Python
  of its own, from another folder.

---

## v3.0.0-beta1 (from v2.31.3): a preset that keeps the subfolders needs this version

Existing presets, folder lists and command lines do what they did, but for the few at
the end. What is new must not go back to an older copy of the scripts:

- **An older version does not know the folder `jxl-photo set aside`**, which the window's
  *Free up space* makes. v2.31.3 and before take the originals in it for new photos when a
  run starts at a folder above it (the top of the drive): they get JXLs in there, and a run
  that deletes its sources can delete them. Update every copy of jxl-photo that runs on
  that drive before you set originals aside, or keep its runs to the photo folders
  ([what the folder is](guide_delete_safely.md#the-folder-jxl-photo-set-aside)).
- **A preset saved with *Keep the subfolders*, and a folder list with the
  `KeepFolders` column,** are refused by v2.31.3 and older (exit 2, nothing
  written), rather than run without it: all photos would land in one folder.
- **"Repeat the last job" is not protected that way:** an older copy that reads the
  same settings file repeats such a job without the subfolders.

What an existing command line does differently:

- **`--delete-source --delete-skipped` over masters made without loss** (encoder) asks for
  identical pixels, also in a run at a lossy distance. Before, that run's looser comparison
  let the TIFF go. A TIFF whose JXL is as it was written goes as before.
- **The setting `EXCLUDE_FOLDERS`** at the top of the encoder and the decoder holds, as the
  documents say. Before, it was put aside in every run without `--exclude-folders`. If you
  changed it, look at what it names ([leaving folders out](modes.md#leaving-folders-out)).
- **A folder list with one folder written in two ways** (a junction, a share of this
  computer, `\\?\`, a dot at the end) is refused when two of its rows write into it or read
  it twice, as it was when they were written alike.
- **A `TEMP_DIR` or `--staging` that refuses writes** ends the run at its start, with a
  line. A dry run says it for `TEMP_DIR` too.

---

## v2.31.3 (from v2.31.2): a copy made from a JXL is refused in its place, and so is another photo of the same name

Nothing to do for most libraries. What an existing command line may do
differently:

- **A TIFF, JPEG or PNG that is a smaller copy of the JXL it would replace is
  refused** (exit 1; the JXL and the copy both stay), where it was converted
  over it: a `--depth 8` or `--none` decode, or a resized export, left beside
  the master. A scheduled sync says so at every run until the copy is moved,
  renamed or deleted
  ([what is refused, what goes through](behavior_and_limitations.md#a-copy-made-from-a-jxl-never-replaces-it)).
  Whether an earlier version replaced one of your masters that way:
  [known issues](known_issues.md#a-master-replaced-by-a-smaller-copy-made-from-it--before-v2313-1111-1113).
- **Another photo under the name of an existing output is refused** (exit 1,
  both files stay), where it was "up to date" or written over the older photo:
  two files with different capture times, or a JXL made from `foto.jpg` beside
  `foto.tif`. A corrected clock can be the reason too. Each such file is a photo
  without a JXL of its own, or one whose JXL has another time than it; a dry run
  lists them ([what to do](messages.md#a-file-was-refused)). In a run
  that deletes, a file or an output without a capture time (a scan) is compared
  by its picture before one replaces another, and another scene is refused;
  `--undated-other-scene replace` goes back to writing over, and names each one
  ([the rule](behavior_and_limitations.md#another-photo-of-the-same-name)).
  Two everyday cases meet it:
  - **a capture time corrected or added in files that keep their date**
    (film-metadata-injector and `exiftool -P` keep it). A corrected time is
    refused; one added to scans that had none is "up to date", exit 0, and
    **their JXLs stay without the time**, as with every earlier version. Either
    way run that folder once with `--overwrite` and your usual options, then
    `--sync` as always:

    ```powershell
    py jxl_photo.py encode "D:\Scans\Roll 12" --mode 8 --overwrite
    ```

    **JPEG scans archived without loss** refuse that run ("the lossless archive
    of a DIFFERENT JPEG"). Move their old JXLs away and archive them again:

    ```powershell
    mkdir "D:\Scans\Lab 3 - old JXLs"
    Get-ChildItem "D:\Scans\Lab 3" -Filter *.jxl | Move-Item -Destination "D:\Scans\Lab 3 - old JXLs"
    py jxl_photo.py transcode "D:\Scans\Lab 3" --mode 8 --force-transcode
    ```
  - **a numbered series exported again under other numbers** (`Event_001...`, one
    photo added in front): move the old JXLs of that folder away first.
- **The check of a lossy page looks at its worst part too**, up to distance 0.25:
  a partly wrong JXL keeps its TIFF (exit 1).
- **A TIFF whose camera maker note ExifTool cannot read is never deleted**, nor
  one with rows of picture its header hides, nor a PNG whose `sBIT` chunk is not
  true (refused in a lossless conversion, exit 1).
- **A JPEG or PNG converted at a distance above 1** is refused as "not this
  picture" below 18 dB, not 25: grainy scans go through now.
- **The decoder's `--none` writes one mark** in the TIFF's XMP: that it is a
  reduced copy, and of which JXL. The picture, the EXIF and the missing
  profile are as before.
- **A JPEG or PNG saved again while the transcoder encodes it** is an error of
  that file (exit 1); the next run archives the new version.
- **A volume that cannot flush a file to the disk**: nothing is replaced in
  place there (exit 1, the original stays).
- **The recompressor refuses a JXL that is a smaller copy of the master it
  would replace** in its output folder (made from an 8-bit or `--none` decode,
  or an 8-bit export of that master): exit 1, both files stay.
- **Scans with SilverFast's maker note and a camera's name** archive whole and
  silently, and decode without `--exiftool-ignore-minor`. A JXL this version
  makes of one needs this version (or the flag) to become a TIFF again. With
  the note on a later page, or a later page with an EXIF of its own beside a
  note on the first, v2.31.2 cannot decode the group even with the flag.
  JXLs made earlier: [known issues](known_issues.md#silverfasts-maker-note-left-out-or-a-scan-that-needs-a-flag-to-come-back--before-v2313-1118-1119).
- **A Motion Photo with more than 4.26 MB after its picture** is listed as
  `unsupported`, not `environment`, by a lossless run, and
  `--on-imperfect complete` now sends its original
  ([phone photos](guide_jpeg_archive.md#phone-photos)). It was and is an
  error, and the JPEG stays.

- **New, and nothing changes until you use it:** `jxl_photo.py setup` can give
  jxl-photo its own libjxl, ExifTool and ImageMagick, before the PATH
  ([which programs jxl-photo runs](install.md#which-programs-jxl-photo-runs)).
  v2.31.2 and older do not know that choice: with two versions of jxl-photo on one
  computer, the older one runs the PATH's tools.
- **With libjxl 0.11 on the PATH**, a smaller copy of a turned photo is an error; it
  lay on its side before
  ([known issues](known_issues.md#a-smaller-copy-of-a-turned-photo-lies-on-its-side--with-libjxl-011-before-v2313-1140)).
  So is a copy of a lossy JXL that holds a scanner's or table profile whole: the TIFF
  made from it had wrong colours
  ([known issues](known_issues.md#a-copy-of-a-scan-gives-a-tiff-with-wrong-colours--with-libjxl-011-before-v2313-1144)).

Not new, but worth knowing: **after putting TIFFs back from an old copy, run a dry
run first.** TIFFs with a new date and other bytes than their JXLs were made from
are encoded over those JXLs; the run says how many. Copying with Explorer or
`robocopy` keeps the dates, and then nothing happens.

## v2.31.2 (from v2.31.1): what an existing command line does differently

Nothing to do for most libraries. A command line, a preset or a manifest of
v2.31.1 makes the same files: the same pixels and metadata, the same exit
codes, the same sources deleted and kept. What it may do differently:

- **Every photo that did not become a perfect JXL is named**: a block
  `Not a perfect JXL (N):` at the end of the run (WARNING lines), a key
  `not_perfect` in `--summary-json` and in a `--serve` answer, and a file
  `jxlphoto_not_perfect.txt` in a destination folder that has such a photo
  (an error, a source kept, a JXL that leaves something out). That file
  holds the full path of each source, so it goes with the folder if you
  share the folder; it can be deleted at any time (no run reads it to
  decide anything, and the next run writes it again).
- **`--run-preset` exits 2 when it refuses a preset before anything
  starts**: options that cannot run together, a preset that deletes or
  replaces in place, its folder or its manifest gone, a corrupt preset. It
  was 1, the code of a run that finished with errors; 2 already meant "no
  preset has that name". A batch file that treats 1 and 2 alike needs no
  change.
- **`--strip` with `--delete-source` is refused** (exit 2, nothing touched),
  in the encoder, the wizard, a manifest, a preset and `--serve`; so is
  `STRIP_METADATA = True` with a delete. Such a JXL holds none of the TIFF's
  EXIF, XMP, IPTC or GPS: run the delete without `--strip`.
- **A lossy JPEG or PNG → JXL with the transcoder checks the JXL's pixels in
  every run**, not only with `--delete-source`: a JXL below its PSNR floor
  is an `ERROR` (exit 1), kept as `<name>_jxlphoto-error.jxl` and converted
  again by the next run. On 70 real JPEGs none failed at `--distance` 1, 3
  or 6, two did at 10. Such a run is slower: one more decode per file (a
  third longer on a run of 11 JPEGs).
- **A `MASTER_MAX_DISTANCE` set below 0.05** (the default, 0.1, is not
  concerned): with libjxl 0.12 or 0.13 a TIFF encoded below 0.05 is encoded
  at 0.05 and its record says `d=0.05`; with a libjxl the toolkit has not
  measured (not 0.11 to 0.13) the record keeps the distance asked. Either
  way the TIFF is kept like any TIFF above the limit, and so is the TIFF of
  an existing master whose record names such a distance. With such a cjxl
  only `--distance 0` meets the limit, and the KEEP lines say so: to delete
  those TIFFs, encode at 0 or raise `MASTER_MAX_DISTANCE` to 0.05.
- **A TIFF put by hand beside its JXL**, in the JXL's folder, byte for byte
  the photo the run converts, is left out with an INFO line; v2.31.1 stopped
  with "Duplicate output destination". Every other shape stops as before.
- **Words**: some KEEP lines say more (`up to date`, what the JXL leaves
  out), and one count moves: a `--sync --delete-source --delete-skipped` run
  over a master whose encode left out an EXIF tag counts it as left out, no
  longer in `metadata_unexpected` (the TIFF is kept either way).
- **New, only when you ask for it**: `--on-imperfect complete` or `all` (the
  wizard's *Imperfect photos* row) copies the original of an imperfect photo
  into its JXL's folder; `--move-originals` (the TIFF encoder, with
  `--delete-source`; the row's `[m]`) moves it: copied, compared byte for
  byte, its JXL's pixels checked, then the source deleted. Such a run writes
  `jxlphoto_sent_originals.txt` (and, for an instant,
  `jxlphoto_sent_originals.txt.lock`) in that folder: that record must stay
  with the folder. Sending originals needs the overwrite guard on: with the
  guard off `complete` and `all` are refused (exit 2, nothing started).
  [The complete destination](guide_complete_destination.md).
- **Files earlier versions wrote**: a lossy JXL written at a distance from
  0.01 to 0.049 by a version that ran libjxl 0.12 or newer names that
  distance in its record, but its pixels are those of 0.05. Only the record
  is wrong, and the toolkit reads it right: nothing to do
  ([known issues](known_issues.md), #1018).

---

## v2.31.1 (from v2.31.0): what an existing command line does differently

Coming from v2.31.0, this section and the next one apply. Nothing to do for most libraries: the masters, the copies and the archives
earlier versions wrote stay valid. Most changes keep a file in a case where
it used to be deleted or written over, each with a `KEEP` or `REFUSED` line
that says why. What a command line you already use may do differently:

**TIFF encoder**

- **The D50 patch is off by default** (`D50_PATCH_MODE = "off"`). It never
  changed a pixel; a lossless master now keeps the TIFF's profile byte for
  byte in its codestream too. Masters made with it need nothing.
  `--d50-patch auto` gives the old behaviour; a preset or a repeated job that
  saved `auto` keeps sending it.
- **`--delete-source` keeps a TIFF encoded above distance 0.1**
  (`MASTER_MAX_DISTANCE`): see the section below.
- **A TIFF with no readable page ends the run with exit 1** (it was 0 with a
  warning).
- **A lossless page whose profile cjxl refuses** is encoded without it, the
  profile kept in the XMP, with a warning (it was an error).

**TIFF decoder**

- **The default depth policy is `preserve_original`** (it was
  `preserve_thumbnails`): an 8-bit page that is not a thumbnail comes back
  8-bit. A preset that saved its depth policy keeps it.
- **`--target-icc` without `--matrix`** is a usage error (exit 2); it was
  ignored. `--matrix` on a lossless master is an error for that file.
- **`--overwrite --delete-source` never replaces an original TIFF** (one
  without the decoder's marker): it is refused and the JXL kept.
- **`--delete-skipped` keeps the JXLs whose TIFF has no pixel record**
  (decoded before v2.8.1): decode those again with `--overwrite` first.
- A Capture One export archived from now on comes back with its preview page
  rebuilt, as the original had it, instead of the decoder's own preview.

**JPEG transcoder**

- **A PNG without `--bit-depth` follows its master**: an 8-bit master gives
  an 8-bit PNG (it was 16-bit), and `--delete-source` then keeps the JXL.
  `--bit-depth 16` gives the old result.
- **`--output-name converted` typed by hand now writes to a folder named
  `converted`**; before, that value meant "not given" and the output went to
  `converted_jxl` or `recovered_jpeg`. Leave the flag out for those folders.
  The setting `CONVERT_OUTPUT_FOLDER` now moves the output when you change it.
- **A missing input, or `--workers 0`, ends with exit 2** (it was 1).
- **A JPEG or PNG re-encode** no longer writes over a JXL without the
  toolkit's marker unless `--overwrite` is typed, and never over the JXL its
  source was exported from. An auto run with `--delete-source` stops (exit 2)
  when a JPEG or PNG would land on a JXL it leaves as it is.
- 8-bit exports with a colour conversion are now converted at 16 bits and come
  out a little different (more exact); existing ones are not remade by a
  sync. A grey master's new copies are labelled `grey`.

**Recompressor**

- **A run that deletes or replaces in place compares the pixels** of each
  re-encode first: slower, and it needs djxl, numpy and imagecodecs (exit 2
  before any file without them).
- **`ON_UNKNOWN`, `ON_REGENERATION`, `JBRD_POLICY` and `KEEP_SMALLER` are no
  longer read from the settings file** (a warning): set them at the top of
  `jxl_recompressor.py` or with their flags.
- A delete gate that refuses the whole run ends with exit 1, and a JXL whose
  `jbrd` box cannot be read is an error for that file.

**Every script**

- **Every JXL encoded from pixels carries an integrity record of its picture
  data** (`jxlphoto-codesum`), and one that does not match is an error: the
  file is not decoded, replaced or trusted to delete its source. **Do not
  recompress, or decode and re-encode, with a version before 2.31.1 what
  this version wrote**: the older version copies the master's record into a
  file it does not describe, and this version refuses that file
  ([the way out](messages.md#a-file-was-refused)). Masters written
  before have no record and are used as before.
- **A staging folder or `TEMP_DIR` inside the input folder is refused**
  (exit 2): pick a folder outside it.
- **A move out of staging to another drive is read back** in every run
  (`VERIFY_STAGING_COPY`; it can be turned off for runs that do not delete).
- **A JXL whose XMP ExifTool cannot parse** stops a run that would write over
  it, delete it or recompress it (exit 1 for that file). Without `jxlinfo`, a
  delete gate that cannot read a JXL's header keeps the JXL.
- The encoder's ICC test cache is refreshed once.

**What a run keeps or refuses now**

- **A damaged or cut-short TIFF, JPEG or PNG is an error** (exit 1): nothing
  is written for it and nothing is deleted. A TIFF the encoder reads, and a
  JPEG or PNG the transcoder converts with `--force-convert` (not a JPEG at
  `--distance 0`), are checked first; before, the codecs filled the missing
  part and the run said OK ([what is checked](behavior_and_limitations.md#a-damaged-tiff-is-an-error-never-converted-or-deleted)).
- **A lossy JPEG or PNG -> JXL compares pixels before it deletes the source**
  (it needs numpy and imagecodecs; without them the source is kept), at 25 dB
  of PSNR at any distance (below it the file is an error, exit 1, and the
  source is kept), and the source is kept when it holds what the JXL
  leaves out (a comment, JUMBF/C2PA, a vendor's APP segment, a PNG's private
  chunk; [the list](behavior_and_limitations.md#what-a-lossy-jpeg-or-png--jxl-leaves-out)).
- **A lossy master asks more of its pixels at a low distance**: the encoder
  and the recompressor take 32 dB of PSNR up to distance 0.1, 25 up to 0.25,
  22 up to 0.5 and 20 above (it was 20 at every distance). A page below its
  floor is an error and its source is kept.
- **A TIFF page's private tag or Photoshop block over 4 KB**, up to 64 MB,
  rides in the master's tag box and comes back in the decoded TIFF. Above
  64 MB, or with layers, SubIFDs or DNG private data, `--delete-source`
  keeps the TIFF.
- **Every output is read back and compared with its source, tag by tag.**
  What it cannot hold (a JPEG's comment, an XMP copied field by field, a
  private tag over the tag box's limit...) is said per file (`Metadata left
  out`) and the source is kept at every delete and every in-place
  replacement; a difference nobody expected is that file's error (exit 1)
  and nothing takes its final name. The end of the run counts them
  (`Metadata: N file(s) with something left out, M with an unexpected
  difference`), and `--summary-json` has two new keys, `metadata_left_out`
  and `metadata_unexpected` ([the messages](messages.md#metadata-check-n-differences-in-the-log)).
- **`--delete-skipped` reads an existing output the same way**: a master that
  never carried its TIFF's metadata (a plain `cjxl` file adopted with
  `--provenance adopt`) keeps its TIFF, and the decoder compares every page
  of a TIFF it finds already there. An output an earlier version wrote is not
  held back for what that version's ExifTool copy changed without changing a
  value; any other difference keeps its source, even a minimal one
  ([known issues](known_issues.md): how to delete such a source anyway).
- **An ExifTool older than 12.71** gives one warning per run: it adds the EXIF
  tags it calls mandatory to every block it writes, those differences count
  as "left out", and their sources are kept. `py jxl_photo.py setup` updates it.
- **The EXIF is carried as stored** (master, decoded TIFF, recompressed copy,
  the transcoder's lossy outputs): nothing is added (`ColorSpace`,
  `ExifVersion`, `YCbCrPositioning`...) and no value is rewritten. A
  comparison with a file an older version wrote shows those tags missing.
- **A staged output that is gone when its folder leaves staging is an error**
  (`STAGING FILE MISSING`, exit 1); it used to count as written.
- The recompressor has a new opt-in flag, `--exiftool-ignore-minor` (the
  decoder's was there before): an EXIF whose maker notes ExifTool cannot
  parse is written past, unchecked.

**The wizard**

- **"Recompressed before" starts at `copy`** (it was `convert`): a JXL copy
  job copies a master already recompressed lossy instead of adding another
  generation. Set the row to `convert` on the review for the old behaviour;
  presets keep what they saved.
- A new job uses the scripts' effort, JPEG quality and distance unless you
  chose one in Settings → 1 (the same numbers with unedited scripts).
- `DELETE_SOURCE = True` at the top of a script asks for the time like `[D]`,
  and `--run-preset` refuses such a job unattended.
- A preset saved with `--no-adopt-scan` runs with the check.
- A folder-list row that ends with exit 2 no longer stops the rows after it.
- Menu 6 (Explorer thumbnails) runs a dry run first unless you answer `n`.

---

## v2.31.1: --delete-source keeps a TIFF encoded above distance 0.1

An existing `--delete-source` command line of the TIFF encoder at a distance
above 0.1 now keeps those TIFFs, and says so (a `KEEP source` line per TIFF
and one line at the end; no error, same exit code). The same for
`--scan-distance` and `--eight-bit-distance` above 0.1, and for
`--delete-skipped` over outputs written above 0.1 (at any step of their
encode record: one encoded at 1 and recompressed at 0.05 since still counts
as 1). The JXLs are written as before, and nothing earlier versions wrote is
wrong.

What to do: nothing — or lower the distance to delete such TIFFs (`--overwrite`
for the ones already encoded), or, if a high-distance JXL really is meant to
replace its TIFF, raise `MASTER_MAX_DISTANCE` at the top of
`jxl_tiff_encoder.py` (`None` = the old behaviour). See
[the encoder's page](README_jxl_tiff_encoder.md#a-jxl-above-distance-01-does-not-replace-its-tiff-master_max_distance).

---

## v2.31.0 (from v2.30.2): what to check

Coming from v2.30.2 or earlier, every v2.31.0 section below applies; each is
named after the test release that made the change. In short, what an existing
command line does differently:

- **`--verify-roundtrip` without `--delete-source` checks every page** of a TIFF
  → JXL run (and needs djxl); it used to do nothing without a delete.
- **A temp folder with `%` in its path, or a TMP of 261 characters or more, is
  refused** at the start of every run, before any file is touched.
- **Several runs that delete keep files they used to delete**, each with a
  `KEEP` line that says why: a colour-converted or resized export's master, a
  JPEG archive without its checksum line, a master with TIFF tags under a
  16-bit PNG export, a Motion Photo under a lossy JXL, and more (the sections
  below).
- **Files earlier versions wrote wrong** — VueScan RGB + infrared scans, grey
  scans at a lossy distance, a few others — are listed, with how to find and fix
  them, in [known_issues.md](known_issues.md).

## v2.31.0 (since rc8): deletes keep the original in more edge cases

Nothing to do: these runs now keep files the earlier versions deleted, each
with a `KEEP` line that says why.

- **A 16-bit PNG export with `--delete-skipped` keeps a master whose PNG is
  already there** (#747): the PNG may have been retouched since. To replace
  such masters, export them again in a run that writes the PNG
  (`--overwrite --delete-source`).
- **A lossy JPEG → JXL with `--delete-source` keeps a Motion Photo** (the
  video after the picture is not in the JXL) **and a JPEG with other data
  after its picture** (#748). A lossless archive (`--force-transcode`) holds
  the whole file and deletes as before.
- **A JXL with more extra channels than one alpha** (another program's file
  with a depth channel, for example) is kept by a decode to TIFF or to a
  16-bit PNG (#750).
- **A file whose marks ExifTool could not read** during a deleting run is kept
  (#753), and so are a decoder's JXLs whose profile it could not read (#746):
  run again once ExifTool reads them.
- **A lone `--delete-skipped`** (without `--delete-source`) is no longer
  refused next to a resize, a colour conversion or `--restamp-then-sync`: it
  deletes nothing, as the warning says (#756).
- **A custom folder name in the settings that hides files** is a WARNING now
  (#758). If it names your own exports (a decoder restoring into the folder
  the exports came from, for example), give the setting another name.
- **An in-place recompression of a multi-page group** keeps each original
  under a second name, `<name>.<id>.jxlphoto-swap`, until the group is
  replaced (#752). After a run killed at that moment, the next run removes
  such a name, or says what to do with it.

## v2.31.0 (since rc7): scans; JPEG archives kept without their checksum; auto mode

- **VueScan's RGB + infrared scans** archived by any earlier version have no
  `jxlphoto-extrasamples` marker, so their copies are see-through and their
  Explorer thumbnails nearly white (#729). **What to check:** if you archived
  such scans, add the marker by hand and remake the thumbnails and copies —
  the commands, tested, are in [known_issues.md](known_issues.md). New
  archives get the marker.
- **A lossy master of a grey TIFF with a grey profile** kept that profile in
  XMP only (#731): the toolkit decodes it right, other programs show it with
  the sRGB curve. Encode such TIFFs again with `--overwrite` if you want them
  right everywhere; grey scans archived lossless (the default) are not
  concerned. The first run after the upgrade tests each colour profile once
  more (a few seconds per profile).
- **The JPEG recovery (JXL → JPEG, bit-exact) with `--delete-source` deletes
  an archive only when the JPEG matched its `checksums.md5` line** in that
  run (#733). An archive without its line (another program's, a `.jxl`
  copied alone) or a run with `--no-verify` keeps its JXLs, each with a
  `KEEP` line: delete them by hand once you have checked the JPEGs. The
  toolkit writes the line for its own archives.
- **`--repair-jbrd` exits 1 for two more answers:** `REBUILDS ANOTHER JPEG`
  (the rebuilt JPEG is not the one the archive's line names — with djxl 0.11
  or 0.12, likely an archive of #669's kind: check it with djxl 0.13) and
  `COULD NOT BE READ` (it used to count such a file as "without jbrd").
- **A 16-bit PNG export with `--delete-source` keeps a master that carries
  its TIFF's own tags** (IPTC, Photoshop resources, a scanner's private tags),
  each with a `KEEP` line — that is most masters made from Capture One TIFFs.
- **A decode to TIFF with `--delete-source` keeps a lossless JPEG archive**
  (a JXL made from a JPEG), with a `KEPT` line: only the transcoder's
  bit-exact recovery deletes it.
- **Auto mode with `--to-srgb`/`--icc-profile` converts the lossless JPEG
  archives too** (they came back bit for bit, in their own profile). A JPEG an
  earlier run recovered at that place is not one of the run's copies, so it
  is refused (an error, exit 1), not overwritten: delete those JPEGs (the
  archive gives them back any time) and run the export again.
- **A JPEG/PNG → JXL run in mode 6, or mode 7 without a subfolder, leaves
  out the toolkit's own JPEG/PNG exports** (`jxlphoto-derived`), and a
  recursive run skips the transcoder's output folders where it writes them:
  a renamed recovered folder (modes 1/3), the run's `--export-jpeg-folder`
  (modes 6/7), mode 4's `JPEG_recovered` wherever it sits in a folder name.
- **The auto `--sync` resume** of a folder holding JPEGs and their archives
  (`--mode 8 --sync`) runs now: a JPEG and the archive its `checksums.md5`
  line names are up to date (it used to stop with exit 2).
- **`--provenance adopt` is stricter, and judges an archive by its own kind**:
  a lossless one must decode pixel-identical, a lossy one reach 35 dB
  (`ADOPT_MIN_PSNR`), and a capture time that differs refuses it. An archive
  written at a high distance may now be refused (its TIFF stays;
  `--no-adopt-scan` adopts it); a lossy archive under a `--distance 0` run is
  no longer refused for that alone.
- **Copies of a SilverFast scan's infrared page** are no longer made; delete
  those already made (the command is in [known_issues.md](known_issues.md)).

## v2.31.0 (since rc6): masters of later TIFF pages; manifests; expert-flag deletes

- **Masters of page 1 and after of a multi-page TIFF made by rc5** can carry
  a wrong EXIF orientation ("Rotate 180", or page 0's) and page 0's
  resolution unit (#713). **What to check:** if you archived multi-page TIFFs
  with v2.31.0-rc5, list those masters with the command in
  [known_issues.md](known_issues.md) and encode their TIFFs again with
  `--overwrite`. No other version wrote them.
- **A manifest row whose Source is missing** (a drive not plugged in, a
  renamed folder) is an error of that row now: the other rows run, and the
  run ends with an error. It used to stop the whole manifest.
- **An unattended manifest (a preset) ends with an error when a row was
  cancelled** — a script's own question with nobody to answer it. It used to
  exit 0. A JXL → JXL row in mode 2 whose Destination sits inside its Source
  folder and already holds JXLs replaces those files in place: the wizard asks
  its in-place confirmation for it up front, and refuses it unattended — a
  direct run, a repeat and a preset of that layout too (the script used to
  ask its own question).
- **A `--delete-source` typed in the expert flags is a delete like [D]** for
  every check before the run: next to `--no-overwrite-guard`, a derivative
  flag (`--resize-*`, `--sharpen`, `--output-icc`, `--to-srgb`,
  `--icc-profile` — not a profile on the bit-exact JPEG route, which ignores
  it), the decoder's `--none` or an option that never goes with a delete
  (`--restamp-then-sync`, `--exiftool-ignore-minor`), typed there or chosen in
  the wizard, the run is refused before the confirmation instead of by the
  script after it; the overwrite guard a job remembered as "off" stays on. In a manifest whose rows cannot all delete (a lossy JPEG export,
  an OutputICC row), use 'Delete originals' ([D]): the wizard leaves the
  delete out of those rows, which it cannot do for a flag.
- **A preset of a mode-6/7 job keeps the export marker it ran with** from now
  on; a preset saved before keeps following the marker in Settings.
- **Settings (menu 9) no longer asks "Confirm before delete?"**: nothing ever
  read the answer — every delete asks for its HHMM token.
- **The transcoder's resized, sharpened or colour-converted copy of an RGB+IR
  scan** has no fourth channel any more (the infrared made its colours wrong);
  a faithful decode keeps it.

## v2.31.0 (since rc5): colour-converted exports never delete; a failed check renames the JXL; Ctrl+C

- **A JXL → JPEG/PNG with its colour converted is a derivative** (the
  transcoder's `--to-srgb`, `--icc-profile`), as the recompressor's
  `--output-icc` always was: it never deletes its source, and it carries
  `jxlphoto-derived` instead of the master's `jxlphoto-src`/`srcsum`.
  **What to check:** a command line that combines a colour conversion with
  `--delete-source` converts and keeps the sources now. The same colour-only
  command run again over what an older version exported skips those files,
  as before, instead of refusing them; `--overwrite` remakes them as
  derivatives. 16-bit PNGs an older version
  converted this way are listed in [known_issues.md](known_issues.md) (#691),
  with what to do before a deleting run over them.
- **A JXL that fails its round-trip check before a delete is an error**
  (the encoder, `--delete-source`): the run exits 1, the TIFF is kept and
  each failing page's JXL stays beside it as `<name>_jxlphoto-error.jxl`, so
  the next run encodes that TIFF again. No script takes such a file as a source; delete it once
  you have looked at it. Until rc4 the run said OK and the failed JXL kept its
  name.
- **Ctrl+C finishes the files in progress** (every script): no file starts
  after it and no source is deleted after it, the summary is printed, the exit
  code is 130. A second Ctrl+C stops at once. The recompressor used to delete
  the converted sources after a Ctrl+C; it keeps them now.
- **The wizard: each task remembers its own last values.** A new job starts
  from the last job of the same task (the staging folder and the number of
  workers stay the last job's, whatever its task); after the update, the
  first new job of another task than your last one starts from your Settings
  and the scripts' settings. A value left at the script's setting follows
  that setting when you change it (menu 9). *Repeat last job* and the presets
  replay what the job ran.
- **New masters and copies differ in the bytes of their Explorer thumbnail:**
  it is made from the image in memory now, not from a decode of the finished
  file (the same pixels for a lossless master with a colour profile). Nothing
  to do; a comparison of files by their hash across versions will see it.

## v2.31.0 (since rc3): a temp folder with `%`, or a TMP of 261 characters, is refused; exact EXIF values

- **A TMP of 261 characters or more is refused (since v2.31.0-rc4).** On
  Windows a process whose TMP (its TEMP when TMP is not set) is that long
  hangs when it starts any program, with nothing on the screen; a run used to
  wait forever on its first cjxl, djxl or ExifTool. Every script, a serve
  process and the wizard now stop at their start with exit code 2 and the
  variable's name. **What to check:** only the TMP/TEMP a program gives the
  scripts when it starts them; Windows' own is far shorter. `TEMP_DIR` is not
  concerned.
- **A temp folder with `%` in its path is refused.** ExifTool reads a `%` in
  the name of a file it writes or reads a tag from as a format code, and the
  toolkit keeps such files in its temp folder: there some steps failed file
  by file and the encoder kept only part of a TIFF's XMP. From v2.31.0-rc3
  every script stops before its first file, with exit code 2 and the folder's
  name, when `TEMP_DIR` (or, when it is unset, Windows' TEMP and TMP) has a
  `%`. **What to check:** `TEMP_DIR` at the top of each script or in the
  settings overlay, and the TEMP/TMP of a program that runs the scripts.
- **New files carry the exact EXIF values.** A few numbers used to be copied
  through their printed form: a maximum aperture of f/2.83 came out f/2.8, a
  phone's focal length of 6.62 mm came out 6.6 mm. They are copied by value
  now, so a master made again from the same TIFF differs in those bytes from
  one an older version made. Nothing to do: the files you have keep what
  they hold; a comparison of files by their hash across versions will see the
  difference.
- **A run with errors repeats the failed files at its end** (`Errors (N):`,
  WARNING lines). A program that reads the log may see these new lines; they
  never start with ERROR.

## v2.31.0: `--verify-roundtrip` without `--delete-source` checks every page

- **The TIFF encoder's `--verify-roundtrip`, given without `--delete-source`,
  now checks.** Up to v2.30.x it logged "has no effect without
  --delete-source" and checked nothing. From v2.31.0 every page the run
  writes is decoded and compared with its TIFF page before it takes its final
  name (lossless: the same pixels; lossy: the same image, by brightness and
  PSNR). A page that fails, or cannot be checked, is an error: the run exits
  1 and that page gets no JXL (one already there is left as it was).
- **What to check:** your own command lines, `.bat` files, scheduled tasks
  and the wizard's expert flags that pass `--verify-roundtrip` without
  deleting. They now take about a fifth longer on TIFFs and need djxl on
  PATH. The wizard sends the flag only together with `--delete-source`, so
  its presets do not change, and runs that delete are checked exactly as
  before.

## v2.30.0: flags are written in full; a PNG named `.jpg` is refused; modes 6/7 with an output folder

- **A shortened flag is refused.** Python's command-line reader used to
  accept any unambiguous start of a flag: `--delete-so` worked as
  `--delete-source`, `--work 4` as `--workers 4`. From v2.30.0 the four
  scripts accept only the full name and stop with `unrecognized arguments:
  --work` (exit code 2) before doing anything.
- **What to check:** your own `.bat` files, scheduled tasks and the expert
  flags of saved presets. The wizard writes every flag in full, and its
  review refuses a shortened expert flag before the run. Manifests are
  not affected (their columns are not flags).
- **New, optional:** `python jxl_photo.py encode ARGS` runs
  `jxl_tiff_encoder.py ARGS` (also `decode`, `recompress`, `transcode`: the
  names of the Windows program). The scripts still run on their own.
- **A PNG (or another format) saved with a `.jpg` name** is an error in a
  lossless JPEG → JXL run of the JPEG transcoder, and the file stays where it
  is. Before, cjxl encoded its pixels at its own default distance and the run
  logged a lossy JXL as `OK` (nothing was deleted). Rename it to its real
  extension, or use `--force-convert` to encode its pixels at the distance you
  choose.
- **Modes 6/7 of the decoder and the JPEG transcoder, given an output
  folder** (on the command line, or as an explicit Destination on a manifest
  row): when a folder ABOVE your library matches the export marker
  (`Lightroom_Export` and `C1_Export` end in `_Export`), earlier versions
  wrote the outputs below that folder — `Lightroom_Export\16B_TIFF\<your
  library's path>\…` — instead of next to the library's own `_EXPORT`. From
  v2.30.0 they land where the encoder and the recompressor always put them.
  If you ran such a command, look for such a folder. Rows with an empty
  Destination, or one equal to their Source (what the wizard writes), were
  never affected.

## v2.29.1 (and the v2.29.0_beta1 pre-release): the scripts need `jxl_photo_common.py` next to them

- **A release is six files that go together**: `jxl_photo.py`, the four
  `jxl_*` scripts and `jxl_photo_common.py`, the code they share. When you
  update by copying files, copy all six into the same folder.
- A script that does not find it, or finds one of another release, stops
  before doing anything and says so: `jxl_photo_common.py is missing next to
  ...: copy every file of the release into the same folder`. Nothing is
  converted or deleted in that case.
- Nothing else changes: same command lines, settings, presets and manifests;
  archives written by earlier versions are read as before.
- The Windows program (jxl-photo-exe) carries all six; nothing to do there.

## v2.28.0: a small Photoshop block is carried; JPEG/PNG copies drop the TIFF-tag markers

- **New masters of TIFFs with a small Photoshop resource block** (tag 34377,
  4 KB or less: SilverFast, VueScan and others write a 28-byte one) carry it
  in one more marker, `jxlphoto-tifftag:34377`, and the decoded TIFF has it
  back. A larger block (Lightroom and Photoshop TIFFs: a preview, print
  settings) is still not carried; the end of the run says how many. Existing
  masters are not touched.
- **JPEG and PNG copies made from a master no longer carry the
  `jxlphoto-tifftag` markers** (the IPTC block and a scanner's tags, which
  only a JXL → TIFF decode uses). Copies already made keep them; they are
  harmless. `--overwrite` remakes a copy without them.
- **A resize, sharpening or colour run makes no copy of a camera TIFF's own
  thumbnail page** (`<name>_page1.jxl`, at most 160 px, from NX Studio or Fuji
  Hyper Utility TIFFs). If an earlier run made such copies
  (`<name>_page1.jxl` in the copies' folder, `<name>_page1.jpg`), they can be
  deleted by hand; the master's own `_page1.jxl` is part of the archive and
  stays.

## v2.27.1: a lossy JPEG → JXL keeps a JPEG that has an HDR gain map

- **`jxl_jpeg_transcoder.py --force-convert --from-jpeg` (distance above 0)
  with `--delete-source` or `--delete-skipped` keeps a JPEG that carries an
  HDR gain map** (Ultra HDR photos from recent Android phones, ISO 21496-1,
  Apple's): the lossy JXL holds the standard picture only, so the JPEG is the
  only copy of the gain map. The JXL is still written; the JPEG stays beside
  it with a `KEEP` line, and the run names each such file. To archive these
  photos whole and delete the JPEGs, use the lossless transcode (the default
  for JPEGs, or `--force-transcode`). If an earlier version converted HDR
  phone JPEGs lossy and deleted them, those JXLs are complete standard
  pictures; the HDR rendering is not in them. Camera JPEGs (MPO files with
  preview images included) are not affected.

## v2.27.0: the encoder's sync compares the content; the IPTC block is kept

- **`jxl_tiff_encoder.py --sync`, and its default smart sync, skip a TIFF
  whose date is newer but whose content is the same** as when its JXL was
  made (a backup restored without its dates, a folder copied). Before, the
  date alone re-encoded it, at the run's `--distance`. If you used to touch a
  TIFF to have it re-encoded (at another distance, say), use `--overwrite`.
  The check needs a master that records its TIFF's content (`jxlphoto-srcsum`,
  written since v2.0.0); other masters are judged by the date, as before.
  Nothing is written when a TIFF is skipped this way, so each run reads such
  TIFFs again until they are re-saved or re-encoded: after restoring a large
  folder without its dates, expect the start of every sync to take longer
  (the log shows the progress), or run once with `--overwrite`.
- **New masters of TIFFs that have an IPTC block** (every Capture One export
  has one) carry it in one more marker, `jxlphoto-tifftag:33723`, and get the
  IPTC fields their XMP lacks. For Capture One and Lightroom exports the XMP
  already holds them, so only the marker is new (about 200 characters); a
  scan whose capture date was only in the IPTC gains `photoshop:DateCreated`.
  Copies and JPEGs made from such a master carry the marker. Existing masters
  are not touched; `--overwrite` from the TIFF adds it. A TIFF decoded from a
  new master has its IPTC block back, and the XMP fields that were copied.
- **A lossy JPEG → JXL of a JPEG with a broken thumbnail IFD**, which ended
  in an error per file, now converts. Nothing to do.

## v2.26.0: the JPEG of a rotated JPEG's archive keeps its original orientation

- **A JPEG decoded from a JXL made from a rotated JPEG** (EXIF Orientation
  2–8, the usual portrait shot) now comes back as the camera wrote it: the
  pixels in their stored order and the original EXIF Orientation. Viewers
  show it the same way up as before. v2.25.3 wrote it with the pixels turned
  upright and Orientation 1; to keep that, run with
  `--jpeg-orientation upright` or set `JPEG_ORIENTATION = "upright"` (top of
  `jxl_jpeg_transcoder.py`, or the wizard's Settings → script settings). PNG
  and TIFF outputs stay upright. This route needs ImageMagick; without it the
  JPEG comes out upright, with a warning. JPEG copies already made are not
  redone (`--overwrite` redoes them).
- **JXL → PNG of files made from camera JPEGs** (EXIF and no XMP), which
  ended in an error per file, now works. Nothing to do.
- **XMP `tiff:Orientation` is removed** wherever the EXIF Orientation is
  reset to 1 (PNG, TIFF, recompressed copies of a rotated JPEG's JXL).
- **`JXLPHOTO_SETTINGS` naming a file that does not exist** now puts a
  warning in the log (the run still uses the scripts' own settings).
- **Resize, sharpening and colour conversion of sources with the standard
  sRGB profile** (a JXL made from a camera or phone JPEG; a TIFF master in
  sRGB), which ended in an error per file, now work. Nothing to do.
- **The decoder has a new flag, `--exiftool-ignore-minor`**
  (`EXIFTOOL_IGNORE_MINOR`), off by default. A JXL whose maker notes exiftool
  cannot parse (an old phone's JPEG) is still an error when decoded to TIFF;
  the end of the run now lists such files and explains the flag. With it,
  exiftool writes anyway and carries that block over unchecked; it is
  refused together with `--delete-source`.
- **The real-photo battery** (`tools/real_photo_battery.py`) needs `jxlinfo`
  on PATH (it ships with cjxl/djxl).

---

## v2.25.3: a failed move is an error; layered TIFFs and float/animated JXLs are kept; rotated JPEG archives decode upright

- **A move out of staging that fails now ends the run with exit code 1**
  (TIFF encoder, decoder, JPEG transcoder; the recompressor already did).
  Before, a `MOVE FAILED` line (the old output open in a viewer, say) still
  counted as success. The source is kept and the next `--sync` does the file
  again. A scheduled task that reads the exit code now sees such a run as
  failed.
- **`--delete-source` and `--delete-skipped` keep a TIFF with Photoshop
  layers** (tag 37724) or with a private tag too large to carry (Affinity
  Photo's document); the JXL is still written. Such TIFFs stay beside their
  masters, with a `KEEP source` line. There is no flag to delete them: a JXL
  holds the flattened image only.
- **A TIFF with 10- or 12-bit (or 1/2/4-bit) samples is refused** with an
  error instead of being archived unscaled (16 times darker), and
  `--delete-skipped` keeps it even beside a master an earlier version wrote
  from it. 8- and 16-bit TIFFs are unaffected. Such an earlier master is
  dark: re-export the photo at 16 bits and archive it again.
- **The decoder, and the transcoder's 16-bit PNG decode, keep a float,
  deeper-than-16-bit or (decoder) animated JXL** when deleting: the decode is
  not a full copy of it. Only JXLs from other programs are like this.
- **The wizard's JXL → JXL job follows the recompressor's `ON_DOWNGRADE`,
  `ON_REGENERATION` and `ON_SCAN`.** With the shipped settings nothing
  changes. If you set one of them to `skip` or `convert` (in the script or in
  Settings → script settings), new wizard jobs use it; presets saved before
  keep the value they recorded.
- **A JXL made from a rotated JPEG decodes upright**: JPEG, PNG and TIFF
  outputs, and recompressed copies, get EXIF Orientation 1 (the pixels are
  already turned). Outputs made before by these routes show turned twice in
  most viewers: set their Orientation to 1
  (`exiftool -Orientation#=1 -overwrite_original <file>`), or decode them
  again with `--overwrite`. This needs `jxlinfo`, which ships with cjxl/djxl.

---

## v2.25.2: a lossy JXL → JPEG/PNG `--sync` leaves a JPEG/PNG it did not write alone

- **`--force-convert --decode … --sync` (or auto mode with `--sync`) no
  longer replaces a same-named JPEG or PNG that carries no `jxlphoto-src`
  marker** — typically the camera's own JPEG next to the master. Every
  JPEG/PNG this decode writes carries the marker, so its own earlier outputs
  are still refreshed as before. Such a file is now listed as refused and the
  run ends with exit code 1, the file untouched. To replace it anyway, run
  once with `--overwrite`; or decode into another folder.
- **Two runs writing the same output folder at the same time:** a file the
  other run wrote meanwhile is no longer replaced; this run reports it as an
  error (exit code 1) and keeps its source. Nothing to do unless you start
  such runs on purpose.

---

## v2.25.0: the TIFF's byte order is kept; a new JPEG quality redoes the JPEG copies

- **Masters, copies and decoded TIFFs keep the TIFF's byte order** (little-
  or big-endian, `II`/`MM`). Capture One, Lightroom and most cameras write
  little-endian TIFFs: nothing changes for them except that their copies (an
  sRGB JXL, a phone JPEG) now come out little-endian too, as the master.
  Big-endian TIFFs (SilverFast scans, some Mac programs) now give a
  big-endian master and decode back to a big-endian TIFF. Only how the EXIF
  numbers are stored changes, not their values. Masters written before stay
  little-endian.
- **A JPEG copy (resized or sharpened) records its quality**, so changing
  `--quality` redoes it on the next sync. JPEGs written before carry no
  quality and are kept: after changing the quality of an existing preset, run
  it once with `--overwrite` to redo them.

---

## v2.24.0: 8-bit TIFFs are archived lossless at d=0.1 and below; the encode record leaves the Title

- **An 8-bit TIFF that is not a film scan is encoded lossless** when the run's
  `--distance` is 0.1 or less (`EIGHT_BIT_DISTANCE = "auto"`). Its JXL is
  bigger than before (about 43 MB instead of 33 MB for 45 MP at `d=0.1`) and
  exact. 16-bit TIFFs and runs at a higher distance do not change.
  `--eight-bit-distance same` (or `EIGHT_BIT_DISTANCE = "same"`) keeps the
  old behaviour.
- **`--delete-skipped` over 8-bit masters archived at `d=0.1` or less by an
  earlier version** now judges them as lossless and keeps their TIFFs (a
  `KEEP` line that names `--eight-bit-distance same`). Add that flag to such
  a run, or re-archive those TIFFs with `--overwrite`.
- **The encode record (`gen=1 | cjxl d=0.05 e=9`) is no longer written into
  the Title** (`dc:description`, which Windows Explorer shows as the Title):
  it moves to the file's `xmpMM:History`, where the scripts read it. A
  caption stays the photo's own. `--encode-tag comment` shows the record in
  Explorer's Comments instead; `--encode-tag title` (or
  `ENCODE_TAG_MODE = "title"`) keeps the old behaviour. `xmp`, the old
  default, now means `history`, so presets and manifests that store it follow
  the new behaviour. Files written before are read as they are; nothing needs
  to be re-archived.

---

## v2.22.0: a JXL → JPEG never deletes the JXL; modes 6/7 anchor below the input and leave derivatives out

- **A JXL decoded to a JPEG or to an 8-bit PNG never deletes the JXL** (#600):
  a JPEG is lossy and an 8-bit PNG may have fewer bits than the master — the
  same rule as the decoder's 8-bit TIFF and the recompressor's derivatives.
  `--force-convert --decode … --delete-source` to JPEG/8-bit PNG now exits 2;
  the automatic JXL → JPEG keeps each JXL it converts lossy (a `KEEP` line);
  the wizard refuses the combination before the HHMM time and a manifest row
  runs without its delete. The bit-exact recovery of a JPEG archive and a
  16-bit PNG still delete.
- **Modes 6/7 anchor on the first `_EXPORT` at or below the input folder**
  (#601). A library kept under a folder whose name also matches the marker
  (`Lightroom_Export`, `C1_Export`) used to anchor there, writing outputs in
  `Lightroom_Export\16B_JXL\…`; they now go below the real `_EXPORT`. If you
  ran modes 6/7 on such a library, the next run writes the outputs in the
  right place: delete the old folder by hand once you have checked it. A run
  pointed AT the matching folder still anchors on it.
- **Modes 6/7 leave out derivatives** (#602): the decoder, the recompressor
  and the transcoder's JPEG/PNG export skip every JXL carrying a
  `jxlphoto-derived` marker (an sRGB or resized copy next to its master)
  unless mode 7 asks for its folder with `--export-subfolder`. Runs that
  stopped on "Duplicate output destination" now go ahead.
- **Expert flags are checked before the run** (#603, #604): a `--mode` there
  is refused (pick the mode in the wizard), and a flag the script does not
  know, or a value outside its choices, is refused before the HHMM time
  instead of failing after it.
- **The wizard is organised by task, and its menu numbers changed.**
  1 New job, 2 Repeat last job, 3 Presets, 4 Folder list (manifest),
  5 renamed folders, 6 Explorer thumbnails, 7 JPEG archives (jbrd), 8 ICC
  test cache, 9 Settings (wrapper defaults, script settings, reset, move),
  D dependencies. A New job asks the task, the folder, the mode and the
  quality, then shows one review screen: `[r]` runs it, `[d]` runs it dry
  first, `[a]` shows every option. A job started with `[r]` right away
  runs what the old wizard ran when every question was answered with
  Enter.
- **Presets and the last job carry over by themselves**: nothing to redo,
  and `--run-preset` runs the same command lines. Presets saved from now on
  also keep the old fields, so an older copy of the toolkit sharing the
  same settings file (an execution copy, the Windows program) still runs
  them.
- **The menu checks once a day whether a newer release is out** (an
  anonymous GitHub request; nothing is downloaded, `--run-preset` never
  checks). Off with `"check_for_updates": false` in the settings file or
  `JXLPHOTO_NO_UPDATE_CHECK=1`.

## v2.21.0: lossy JXL → JPEG/PNG keeps the master's profile; metadata failures keep the source

- **A JXL → JPEG/PNG conversion without `--icc-profile` now gives the output
  the master's own profile** when the master kept it only in XMP (the
  encoder's cautious ICC strategy does this for scanner and table-curve
  profiles). Those outputs used to be labelled sRGB: if you delivered JPEGs
  from such masters, convert them again. A lossy master storing its profile
  as an ICC blob now goes through ImageMagick on that path, so ImageMagick is
  needed there.
- **A failed metadata copy or marker write is an ERROR** in the transcoder's
  lossy conversions, as in the encoder and the decoder: the output is
  removed and, with `--delete-source`, the source is kept. Re-run once
  exiftool works again.
- With `DELETE_SOURCE_REQUIRE_MD5 = False` (not the default), a JXL → JPEG
  recovery without a checksum line deletes the JXL only when
  `djxl --reconstruct_jpeg` reproduces the JPEG on disk.

## v2.20.0: unreadable provenance records are refused; modes 6/7 skip other scripts' folders

Nothing to redo. Two things may look different:

- **"its provenance markers could not be read"**: an existing output whose
  record exiftool could not read (a very busy disk, a file locked by another
  program) is no longer overwritten. Re-run when the disk is quiet; with
  `--no-overwrite-guard` it is overwritten with a warning, as before.
- **Modes 6/7 of the decoder and the recompressor skip the other scripts'
  folders** below `_EXPORT` (`16B_JXL_small`, `recompressed_jxl`,
  `JXL_recompressed`, `JXL_small`, `*_JXL_small`, `JXL_jpeg`, and the names
  configured in those scripts), logged as `Ignored N JXL(s) in other tools'
  output folders`. To decode or recompress such a folder on purpose, use
  mode 7 with `--export-subfolder` set to it. Runs that used to stop with
  "Duplicate output destination" because of those folders now go through.

Optional: if you ran `--restamp-moved` or `--provenance adopt` on masters
with an Explorer thumbnail, menu option 9 puts the thumbnail back in its
documented place before the image data (Explorer showed it either way).

## v2.19.2: IrfanView shows the EXIF of JPEG → JXL files; repair older ones in place

Lossless JPEG → JXL files written before v2.19.2 show no EXIF in IrfanView:
cjxl stored it Brotli-compressed, which IrfanView cannot read (exiftool,
XnView MP and digiKam can). New files store it uncompressed, a median 2.3 KB
more per photo. To repair the ones you have, without touching the image:

- menu option 8, *Repair JPEG->JXL files*, on the folder (audit first, then
  the real run), or
- `py jxl_jpeg_transcoder.py "G:\Photos" --repair-jbrd --dry-run`, then
  without `--dry-run`.

Files it fixed are logged `EXIF MADE READABLE`; each still rebuilds the very
same JPEG (checked before the file is replaced) and keeps its modified date.
This step uses cjxl; without it on `PATH` the run says so and skips it.

Prefer the smallest file over IrfanView? Set `COMPRESS_METADATA_BOXES = True`
at the top of `jxl_jpeg_transcoder.py` (or pass `--compress-metadata`); the
repair then leaves the EXIF layout alone.

## v2.19.1: IrfanView shows the EXIF again; repair older files in place

JXLs written by v2.17.0, v2.18.x and v2.19.0 (masters and the copies made
from them) show no EXIF in IrfanView: the EXIF is in the file, but stored
after the XMP, where IrfanView does not look. New files are right. To
repair the ones you have, without re-encoding:

- menu option 9, *Explorer thumbnails for existing JXLs*, on the folder
  (with subfolders), or
- `py jxl_recompressor.py "G:\Photos" --mode 8 --refresh-explorer-thumbnails`

Files it repaired are logged `REORDERED` (or `WRITTEN` when they also got a
thumbnail, with "EXIF box moved before the XMP"). The image data is not
touched and each file keeps its modified date. Re-encoding with
`--overwrite` gives the same result.

The TIFF encoder's `WORKER_MEMORY_FRACTION` is now 1.0 (was 0.8): it may
start a few more workers on the same machine. Set 0.8 back at the top of
`jxl_tiff_encoder.py` if other heavy programs run during your conversions.

## v2.19.0: the ICC copy moves to a jxlphoto-iccprofile marker

Nothing to do for your files. The copy of the original ICC profile that the
encoder keeps in the XMP is now a `jxlphoto-iccprofile:<base64>` entry in
`XMP-dc:Relation` instead of a block appended to `CreatorTool`, so "creator
software" shows only the program's name again
([details](metadata_written.md#the-icc-copy-jxlphoto-iccprofile)).

- **Files written by older versions keep working**, and are not rewritten.
  They move to the new form only when a run writes a new file from them:
  re-encode the TIFFs with `--overwrite` (a sync skips up-to-date masters),
  or recompress.
- **Use v2.19.0 everywhere you decode.** An older version cannot read the
  new marker. A master whose profile is only in that copy (some scanner
  profiles, or `--icc-png-strategy skip`) decodes there to a TIFF with no
  profile, shown as sRGB; other masters keep their colours but get djxl's
  equivalent profile instead of the original one. Update every copy of the
  scripts, and the Windows program, together.

## v2.18.0: deleting TIFFs checks pixels; old thumbnail pages are removed; derivatives skip them

Nothing to do. Five things a run now does that it did not before:

- **A run of the encoder that deletes TIFFs verifies every JXL first.**
  `VERIFY_ROUNDTRIP` is now on by default: before a TIFF is deleted, its JXL
  is decoded and compared with it (identical pixels for `--distance 0`, a
  brightness and PSNR sanity check for lossy). Such runs take roughly twice
  as long and need imagecodecs (the exe includes it); runs that delete
  nothing are unchanged. For the old structure-only gate, set
  `VERIFY_ROUNDTRIP = False` at the top of `jxl_tiff_encoder.py`. The menu no
  longer asks about it for TIFF → JXL while it is on.

- **The encoder removes a thumbnail page an earlier encode of the same TIFF
  left behind** — after re-archiving with `--thumbnail-mode exclude
  --overwrite`, or when a photo re-exported from Capture One no longer keeps
  its thumbnail under `auto`. Only for a TIFF the run rewrote completely and
  that still exists, and only a file that carries that TIFF's provenance
  marker. A leftover real page (a scan saved again without its IR page) is
  never deleted: the run names it with a warning, for you to check.
- **Derivative runs** (the recompressor's `--output-icc`, `--resize-*` and
  `--sharpen`, and the transcoder's resized, sharpened or colour-converted
  JXL → JPEG/PNG) make no derivative of a thumbnail page. Derivatives of
  thumbnail pages written by v2.17.0 stay where they are; delete them if you
  have any (`*_thumbnail*` in the derivative folders).
- **A deleting JPEG → JXL run can delete JPEGs an earlier version kept.** A
  lossless JXL without its `checksums.md5` line — left by a run that was
  stopped midway, or written with `--no-md5` — is now accepted once
  `djxl --reconstruct_jpeg` gives its JPEG back byte for byte, so
  `--delete-source --delete-skipped` deletes that JPEG instead of keeping it
  for good. Every other delete check is unchanged.
- **A lossless JPEG archive is overwritten only by the same JPEG.** A sync or
  `--overwrite` that meets an existing lossless archive with no checksum line
  (transcoder), or an existing lossless archive in the output folder
  (recompressor), now asks `djxl --reconstruct_jpeg` first, and refuses — exit
  code 1, `REFUSING`/`REFUSED` in the log — when the archive holds another
  JPEG. If the photo really changed, delete the old `.jxl` first.

## v2.17.0: thumbnail pages are kept by default; film scans are lossless

- **Film scans are encoded lossless** (`SCAN_DISTANCE = 0`), whatever
  `--distance` the run uses: a scan's JXL is several times larger than at the
  photo distance (a 91 MP negative: ~440 MB lossless, 107 MB at `d=0.05`).
  A scan is a TIFF whose Software tag names a program in `SCANNER_SOFTWARE`,
  or that has an IR channel, or neither a Software tag nor camera EXIF (lab
  scans, Epson Scan; the run lists the folders of these guessed scans before
  it starts, and a camera's 160×120 thumbnail page rules one out). To keep the old behaviour, pass
  `--scan-distance same` or set `SCAN_DISTANCE = None`; `--scan-scope raw`
  keeps only raw scans lossless. Existing archives are not touched by a sync
  run.
- **The recompressor copies film scans verbatim** instead of re-encoding them
  lossy (`--on-scan copy`), including masters archived before v2.17.0 that it
  recognises by their Software tag or IR page. Pass `--on-scan convert` to
  recompress them anyway; derivatives are not affected.

The rest of this section came with the pre-release v2.17.0_beta1:


- The encoder's `--thumbnail-mode` default is now **`auto`**: the embedded
  thumbnail page of a multi-page TIFF is archived as
  `<name>_page1_thumbnail.jxl` (a few % of the master's size) and comes back
  in the decoded TIFF. Capture One's tiny export previews are still left out
  (`THUMBNAIL_DROP_SOFTWARE`). `--thumbnail-mode exclude` keeps the old
  behaviour; `scans` keeps them for scans only (`SCANNER_SOFTWARE`, or an IR
  page).
- **Archives you already have do not change on a sync run**: a TIFF whose
  JXLs are up to date keeps the pages it was archived with. To add the
  thumbnail (and, for film scans, the scanner's XMP settings and private tags
  that v2.17.0 now keeps), re-archive those folders from their TIFFs once with
  `--overwrite`.
- **A wizard answer or preset that chose `exclude`** keeps passing
  `--thumbnail-mode exclude`. Change it in the preset's advanced options if
  you want the new default there.
- Nothing else changes for files without a thumbnail page.

## v2.16.0: lossless outputs carry a small Explorer thumbnail

- The encoder and the recompressor now store a 768 px sRGB JPEG inside their
  outputs (`EXPLORER_THUMBNAIL = "auto"`), in a box of the JXL container that
  other programs skip, for [jxl-thumb](https://github.com/rsilvabr/jxl-thumb)
  0.2.0+: **every** output when jxl-thumb is installed for your Windows user,
  **lossless** outputs only when it is not. About 90 KB per file; ~2 s more
  per 45 MP lossless encode, ~1.2 s per lossy one. To keep the old
  behaviour, set `EXPLORER_THUMBNAIL = "off"` at the top of both scripts or
  pass `--explorer-thumbnail off`.
- Nothing to check in existing archives. To give existing files a
  thumbnail: menu option 9, or
  `jxl_recompressor.py <folder> --mode 8 --refresh-explorer-thumbnails`.

## v2.15.2: a deleting transcoder run leaves JXLs alone unless told to decode

One command line changes, and only when you call the transcoder yourself (the
`jxl_photo.py` workflows already name their direction):

- A **folder** run of `jxl_jpeg_transcoder.py` in auto mode (no `--decode`,
  `--force-transcode` or `--force-convert`) with `--delete-source` now converts
  only JPEGs and PNGs. The JXLs in the folder are left untouched, and the log
  says how many.
- To decode JXLs and delete them, say so: add `--from-jxl` (every JXL, lossy
  ones converted) or `--decode` (lossless recovery of `jbrd` JXLs only).

Before, such a run also decoded every JXL it found, and deleted it. For a
lossy master from the TIFF encoder that meant an 8-bit JPEG in place of the
16-bit master. Details: bug #542.

## v2.15.0: the D50 patch decides by the profile

Nothing to check for the usual setup. `--d50-patch auto` (and `D50_PATCH_MODE
= "auto"`, the default) now looks at the ICC profile instead of the EXIF
Software tag:

- It patches only a near-miss illuminant (Kodak's ProPhoto.icm, which Capture
  One and other programs embed). No exiftool call per TIFF any more.
- A TIFF from another program carrying that profile now gets the same
  normalisation as a Capture One one. The change is invisible.
- `D50_PATCH_SOFTWARE_LIST` is gone. An edited copy of the encoder that sets it
  just stops using it.

## v2.14.0: the overwrite guard can be turned off

Nothing to check: the guard stays ON unless you turn it off. If you rename or
move folders and never delete sources with the toolkit, consider turning it off
(`--no-overwrite-guard`, `OVERWRITE_GUARD = False`, or "Overwrite guard: off"
in the wizard) — see
[Renamed folders and the overwrite guard](behavior_and_limitations.md#renamed-folders-and-the-overwrite-guard).
A preset that deletes sources keeps the guard on: the two together are refused.

## v2.13.0: each output records the version that wrote it

Nothing to check. Two things you may notice:

- Every write now carries its own timestamp in `xmpMM:History`, so re-running
  with `--overwrite` gives a file with a different hash. A backup that compares
  hashes copies it again.
- The recompressor no longer carries XMP fields in a namespace exiftool does
  not know (rare; some third-party apps write their own). The other three
  scripts never did.

When you update a folder of the scripts by copying, copy all five: the
wrapper now warns when one of them is from another release.

## v2.12.0: `--embed-thumbnail` does nothing

Nothing to check. The encoder no longer writes the optional EXIF thumbnail —
no viewer tested reads it. `--embed-thumbnail` is still accepted and only logs
a warning, so scripts, manifests and presets keep working. The
`EMBED_JPEG_THUMBNAIL` setting at the top of `jxl_tiff_encoder.py` no longer
exists; nothing to carry over.

## v2.11.0: the regeneration guard can fire one generation earlier

Nothing to check for masters made from TIFFs. A recompressor run over a file
whose first master came from a JPEG or from a lossy JXL of another program
(`jxlphoto-origin:jpeg`, `jxl-lossy` or `jxl` — only files written since
v2.10.0 carry it) now meets `--on-regeneration` already at `gen=1`. With the
default `ask`, an unattended run (wrapper, manifest, scheduled task) **skips**
such a file where it used to re-encode it; the log says
`SKIP (policy) | … (+1 before this toolkit: …)`. Pass
`--on-regeneration convert` if you do want the re-encode.

## v2.9.0: the recompressor may run more workers than encodes

Nothing to check; the outputs are the same. On the big-memory settings
(effort 8–9 above distance 0.5, effort 7 from distance 3, effort 10) a
recompressor run may now use **more workers than before** while still running
at most as many cjxl at once as fit in memory — the log says
`workers W, cjxl at a time S`. `WORKER_MEMORY_FRACTION` at the top of
`jxl_recompressor.py` went from 0.8 to 1.0 (at 0.8 a typical run has no
memory left over for the extra workers). If you had edited it, re-apply your
value in the new script. The TIFF encoder's setting is unchanged.

## v2.8.1: an edited decode is left alone

Nothing to check. Two refusals you may notice:

- The decoder's sync no longer decodes over a TIFF you edited after decoding
  it, and such a TIFF no longer lets `--delete-skipped` delete its JXL. Pass
  `--overwrite` if you do want the fresh decode.
- The transcoder refuses an `--icc-profile` file that is an input/scanner
  profile (A2B tables, no B2A) — exit 2. Convert to a working space instead
  (sRGB, AdobeRGB, ProPhoto, ...).

## v2.8.0: an overwrite checks whose output it is

A run never overwrites an existing output whose provenance marker names a
**different** source — in every mode, with or without `--delete-source`,
`--overwrite` included. It stops that file with exit 1 and lists it in the
failures. This only meets you when two different photos land on the same
output name.

- Typical causes: two photos with the same name meeting in a folder-collapsing
  mode (2/4/5/6/7), `foto.tif` and `foto.tiff` in one folder, or a folder
  **moved** together with its outputs (the recorded location changed) — for
  the last one re-run with `--provenance content`, or delete the stale output
  if it is really obsolete.
- Transcoder: a JPEG edited in place after its lossless archive was made is
  refused on `--sync` (its checksum no longer matches); delete the old `.jxl`
  to archive it again. `--icc-profile`/`--to-srgb` with `--delete-source`
  exits 2 (a colour conversion is a derivative).
- Decoder: `--none` with `--delete-source` exits 2; `--depth 8` and `--basic`
  decodes keep the JXLs they degrade.
- Recompressor: a lossy file storing its ICC profile as a blob is copied
  verbatim, never re-encoded, and a scanner/table-curve profile is re-encoded
  tagged sRGB with the profile in XMP.
- **Film scans only:** a lossless scan master that an earlier version
  recompressed may have come out with shifted colours. To check one:
  `djxl f.jxl o.png --icc_out=a.icc --orig_icc_out=b.icc` — it is affected
  when `a.icc` and `b.icc` differ. The file cannot be repaired from itself;
  re-archive it from the TIFF if you still have it. The decoder decodes it as
  well as it can and never deletes it.

## v2.6.0: `--workers` can be lowered for you

The TIFF encoder and the recompressor now cap `--workers` so the parallel cjxl processes fit in memory. Nothing changes in the output; a run may just use fewer workers than you asked for, and the log says so (`--workers 30 reduced to 8`). It happens mostly at **effort 7 with distance ≥ 3**, **effort 8–9 with distance > 0.5** and **effort 10**, where cjxl encodes the whole image at once.

- The budget is the memory the system can still **commit** when the run starts, so programs left open (a raw editor can hold 15 GB) mean fewer workers that night.
- To get the workers back: `--buffering 1` keeps those settings on the low-memory streaming path — at effort 7 for files ~1.5 % larger and the same quality, but at effort 8–9 it simply gives effort 7's file (see [Streaming vs whole-image](README_jxl_recompressor.md#streaming-vs-whole-image-what---buffering-1-costs-measured), measured with cjxl 0.12.0); or close other programs before a scheduled run.
- `WORKER_MEMORY_FRACTION` at the top of `jxl_tiff_encoder.py` and `jxl_recompressor.py` sets the share used (default 0.8); `0` turns the cap off.
- If you schedule presets, switch the task to `cmd /k` so a failed run stays on screen: see [Keep the window open](README_jxl_tools.md#keep-the-window-open--or-a-failed-run-goes-unseen).

## v2.5.0: `--delete-skipped` needs a matching provenance marker in every mode

`--delete-skipped` deletes a source whose output **already existed** — a file this run never wrote. Until v2.4.0 the TIFF encoder certified that output by name, timestamp and an integrity check, and the decoder by the mere *presence* of a marker; in the folder-preserving modes (0/1/3/8) a valid, newer JXL of a **different photo** with the same name (a camera's file counter restarting across cards, folders merged) deleted the master TIFF. v2.5.0 requires the output's `jxlphoto-src`/`jxlphoto-srcsum` marker to **match** the source, in every mode.

- **Archives written before v2.0.0 carry no marker**, so `--delete-skipped` now **keeps** their sources (with a log line saying so) where it used to delete them. Nothing is lost; to finish such an archive, re-encode it (`--overwrite`), or stamp it once with `--provenance adopt` in a folder-collapsing mode (TIFF → JXL).
- A folder **moved** as a whole (sources and outputs together) no longer matches under the default `--provenance path`; pass `--provenance content`.
- The wrapper now **always** passes its export marker (menu option 4) to the scripts. If you edited `EXPORT_MARKER` at the top of a script and ran it through the wrapper, set the same marker in the wrapper.

## v2.3.0: TIFFs decoded from JXLs with a table-curve ICC profile

Earlier releases decoded a **lossy** JXL whose ICC profile has a table tone curve (ROMM RGB with its linear toe, eciRGB v2, scanner LUT profiles, Photoshop "Dot Gain" grey) with **wrong colours**, and logged it as OK. The same went for recompressor derivatives and transcoder JPEG/PNG conversions of those files. The **JXLs themselves are fine**: re-decode them with v2.3.0.

- Most archives are not affected: Capture One / Lightroom exports in ProPhoto, Elle's LargeRGB, Adobe RGB or sRGB have a native JPEG XL form, and the encoder's default `cautious` strategy already encoded eciRGB v2 and scanner profiles as "skip", which decoded correctly.
- Affected are files whose table-curve profile passed the cautious test, or files encoded with `--icc-png-strategy always`. To check one: `djxl file.jxl out.png --icc_out=a.icc --orig_icc_out=b.icc` — the file is affected when `a.icc` and `b.icc` differ.
- Decoding those files now needs ImageMagick on PATH (without it the decode fails with an error instead of writing a wrong TIFF).
- The encoder re-tests every ICC profile once on its first run (the cautious cache format changed), so that run is a little slower.

## v2.2.0: four things to check if you come from an earlier release

The audits behind v2.2.0 found paths where earlier releases produced a wrong archive or deleted a source they should not have. v2.2.0 refuses or keeps in every one of them; what it cannot do is repair what an earlier run already did:

- **TIFFs in CIELAB, YCbCr or MINISWHITE photometric** were archived by the encoder as if they were RGB/MINISBLACK — wrong colours, or inverted tones — and reported as a clean encode. v2.2.0 refuses them with a per-file reason. Capture One / Lightroom / NX Studio exports are RGB and unaffected; if you archived scans or files from other tools, spot-check them before discarding the TIFFs.
- **`jxl_tiff_decoder.py --matrix --delete-source`** dropped the alpha channel and deleted the JXL anyway. Under `--matrix` the sources are now always kept.
- **`jxl_jpeg_transcoder.py --force-convert --distance 0 --delete-source`** broke the JPEG reconstruction data and deleted the original JPEG without testing it. The JXLs are still valid images; the bit-exact JPEG is not recoverable from them. `--repair-jbrd --dry-run` tests the reconstruction of every JXL in a folder and reports the ones that fail.
- **`jxl_recompressor.py --delete-source --delete-skipped` in modes 1/3** could delete a source JXL when a same-named output written from a *different* photo already existed. It now requires the provenance proof in every mode.

## JPEG → JXL archives made with v2.0.0 – v2.0.3: check them before discarding the JPEGs

Those versions wrote their provenance marker into the XMP of every JXL — including the lossless JPEG transcodes (`jbrd`). For a JPEG that already carried XMP (typical of Lightroom / Capture One exports) that makes `djxl --reconstruct_jpeg` **fail**: the original JPEG is no longer recoverable bit-exactly, and `--delete-source` deleted those JPEGs anyway. JPEGs without XMP were not affected. The fix stops writing markers into `jbrd` containers and proves the reconstruction before any JPEG is deleted. For existing archives:

```powershell
py jxl_jpeg_transcoder.py "F:\Photos" --repair-jbrd --dry-run   # audit only
py jxl_jpeg_transcoder.py "F:\Photos" --repair-jbrd             # repair
```

A repaired file reconstructs a JPEG with **identical image data**; only its metadata bytes differ from the original. See [Repairing broken JPEG reconstruction](README_jxl_jpeg_transcoder.md#repairing-broken-jpeg-reconstruction---repair-jbrd).

## Coming from v1.9.1 or earlier: two things changed under existing command lines in v2.0.0

**1. `--delete-source` now works in every mode.** In v1.9.1 it was `if DELETE_SOURCE and mode == 8` — outside mode 8 the flag was silently ignored. A saved command or script with `--mode 3 --delete-source` deleted **nothing** then and deletes the originals **now**.

**2. An archive made before this release can be refused.** Runs that delete sources in a folder-collapsing mode (2/4/5/6/7, and mode 0 with an output folder) now check that the existing output really came from the source about to replace it. Outputs written before v2.0.0 carry no such record, so they are refused rather than overwritten. For TIFF → JXL, `--provenance adopt` verifies and stamps them in a single pass; the decoder and the transcoder have no equivalent yet — use a structure-preserving mode (0/1/3/8) for those folders.

Read [Upgrading from v1.9.1](developers/version_history.md#upgrading-from-v191) before running anything destructive. Nothing about ordinary conversion changed: same pixels, same ICC, same metadata.

← [JXL Photo](../README.md) · [All pages](README.md)

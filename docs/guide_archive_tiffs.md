# Archive TIFFs as JXL, and get them back

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

*This page is about the menu and the scripts. Using the window? [Find by task](README.md#i-want-to) leads to its pages.*

How to turn 16-bit TIFF exports and film scans into JPEG XL masters, what the master keeps, and how to get the TIFF back. This page is the guide; every setting and option of the two scripts is in their reference pages ([encoder](README_jxl_tiff_encoder.md), [decoder](README_jxl_tiff_decoder.md)), and the reasons behind the design are in [design_notes.md](design_notes.md).

**On this page:** [In short](#in-short) · [Quick start](#quick-start) · [Which TIFF to export](#which-tiff-to-export) · [Which distance](#which-distance) · [Where the JXLs go](#where-the-jxls-go) · [What is kept](#what-is-kept) · [Run it again](#run-it-again) · [The TIFF back](#get-the-tiff-back) · [Check it yourself](#check-a-round-trip-yourself) · [Scans and 8-bit](#film-scans-and-8-bit-tiffs) · [Deleting](#deleting-the-tiffs) · [After archiving](#after-archiving) · [If something goes wrong](#when-something-goes-wrong) · [Every option](#every-option)

## In short

- **What it does:** `jxl_tiff_encoder.py` writes one JXL master per TIFF (one per page for a multi-page TIFF), lossless or near-lossless. `jxl_tiff_decoder.py` turns a master back into a TIFF.
- **What you get:** a file about a tenth of the TIFF at the default distance (`0.1`), or roughly two thirds of it lossless, with the same bit depth, the exact original colour profile and the EXIF, XMP and IPTC.
- **What stays protected:** the TIFF is never touched unless you ask for `--delete-source`, and then only after its JXL is decoded and compared with it. A TIFF the decoder did not write is never overwritten by a decode.
- **Is it for you?** Yes if you export TIFFs (Capture One, Lightroom, a film scanner) and keep them as your finished images. No if you want to edit RAW files, or if a program you rely on must open the archive itself without a JXL plug-in: then keep the TIFFs, or decode them back when needed.

## Quick start

**In the wizard** (`py jxl_photo.py`):

1. `1` New job, then `1` *Archive TIFFs as JXL masters*.
2. The folder with the TIFFs. Folders to skip: `-` for none (Enter keeps your last answer).
3. The mode: where the JXLs go ([below](#where-the-jxls-go)). `6` for TIFFs inside `_EXPORT` folders, `8` for a JXL next to every TIFF of the tree, `0` for one folder only.
4. The quality: Enter takes `d=0.1`, near-lossless ([which distance](#which-distance)).
5. On the review screen, `[d]` runs it as a dry run first: the list of what would be written, nothing touched. Then `[r]` runs it.

The wizard screens, question by question: [the wizard's New job](README_jxl_tools.md#new-job-menu-1).

**On the command line:**

```powershell
# See what a run would write, without writing anything
py jxl_tiff_encoder.py "D:\Photos\2025\Lake trip" --mode 8 --dry-run

# A JXL next to every TIFF of the tree (the TIFFs stay)
py jxl_tiff_encoder.py "D:\Photos\2025\Lake trip" --mode 8

# Only the TIFFs inside _EXPORT folders, masters into _EXPORT\16B_JXL
py jxl_tiff_encoder.py "D:\Photos\2025" --mode 6

# Lossless instead of near-lossless
py jxl_tiff_encoder.py "D:\Photos\2025\富士山 trip [final]" --mode 8 --distance 0
```

Each run ends with a summary (converted, skipped, errors) and the path of its log. Nothing else is needed for a first archive: the TIFFs are still there, and you can compare the two at leisure ([check a round trip yourself](#check-a-round-trip-yourself)).

## Which TIFF to export

16 bits and ProPhoto: the JXL keeps the colours and the bits it is given. For a JPEG, sRGB or Adobe RGB.
Why, in two pictures: [what to export](two_choices.md#1-what-to-export).

**Which ProPhoto:** the one your program offers is fine. There is one with gamma 2.2 too: [more](two_choices.md#which-prophoto).

## Which distance

`0.1` for what you keep, `0.5` to `1` for copies to look at. The choice at a glance, with a picture: [which distance](two_choices.md#2-which-distance).

The distance is the only quality setting (default: `0.1`). `0` is lossless; above it, the higher the number, the smaller the file and the more is lost.

| Distance | What it is | 45 MP photo (typical) | For |
|---|---|---|---|
| `0` | lossless, pixel-identical | 173 MB | when the archive must be bit-exact |
| `0.05` | the finest lossy step | 42 MB | extra caution; the smallest step cjxl 0.12 and newer can make |
| `0.1` | near-lossless (the default) | 31 MB | masters; grain matched lossless at 100 % in a heavy-editing test |
| above `0.1` | a smaller copy, not an archive | 11 MB at `0.5` | copies you look at; `--delete-source` keeps the TIFF |

- **`d=0.1` is the recommendation for masters.** The grain tests and every size behind it: [sizes and quality](why_jxl.md) and [all the measurements](file_sizes.md#grain-after-heavy-editing-and-as-it-is). A photo can be half or twice these sizes, depending on its detail and noise.
- **Below `0.05` buys nothing** with cjxl 0.12 or newer: every lossy distance up to 0.05 gives the same file ([the distance floor](behavior_and_limitations.md#the-distance-floor-depends-on-your-cjxl-005-from-libjxl-012-on-001-on-011)).
- **Above `0.1` the JXL is not an archive of its TIFF.** It is written as usual, but `--delete-source` keeps the TIFF (`MASTER_MAX_DISTANCE`, default `0.1`): [above distance 0.1](behavior_and_limitations.md#above-distance-01---delete-source-keeps-the-tiff). Lighter copies are better made from the master: [guide_copies.md](guide_copies.md).
- **Film scans and 8-bit TIFFs** get their own distance in the same run, lossless by default ([below](#film-scans-and-8-bit-tiffs); [why film scans are](film_scans.md)).
- **The effort** (default: `7`) changes time and size, not quality; effort 9 gives the same files at these distances for many times the time ([effort 7 or 9](file_sizes.md#effort-7-or-9)).

Choose once. A master is not redone when you change the distance later: the sync compares dates, not settings, so a new distance applies to new TIFFs only, and to the old ones with `--overwrite` ([run it again](#run-it-again)).

## Where the JXLs go

The mode decides where the encoder looks and where it writes; the quality is the distance alone. The ones most used for archiving:

| Mode | Looks at | The JXL goes | Example |
|---|---|---|---|
| `0` (default) | one folder, no subfolders | next to the TIFF, or into an output folder you give | `Lake trip\DSC_0412.jxl` |
| `6` | only inside folders named like the export marker (default: `_EXPORT`) | `_EXPORT\16B_JXL\`, the first folder below the marker dropped | `_EXPORT\TIFF16\DSC_0412.tif` gives `_EXPORT\16B_JXL\DSC_0412.jxl` |
| `7` | like 6, one subfolder of the marker (`--export-subfolder TIFF16`) | the same folder as 6 | |
| `8` | the whole tree | next to each TIFF | `Lake trip\Day 2\DSC_0412.jxl` |

**One folder per roll.** Scanners count from 0001 again for each roll. Two rolls that end in one folder, or one after the other under the same path, give the second photo the name of the first one's JXL: a photo with another capture time is refused, a scan without one can be taken for up to date, or replace the first one's JXL in a run that deletes nothing ([another photo of the same name](behavior_and_limitations.md#another-photo-of-the-same-name)).

Every mode, the folder names of each script, what modes 6 and 7 leave out, `--exclude-folders` and what happens when two TIFFs would land on one JXL: [modes.md](modes.md).

## What is kept

**The image.** Every page of the TIFF, at its own bit depth: a 16-bit TIFF gives a 16-bit JXL. Lossless gives the same pixels back; a lossy distance gives the pixels of that distance. A multi-page TIFF becomes one JXL per page (`photo.jxl`, `photo_page1.jxl`, ...), and the decoder puts them back together. The embedded thumbnail pages are kept, except the tiny preview Capture One adds to every export, which is recorded and rebuilt by the decoder ([multi-page TIFFs](behavior_and_limitations.md#multi-page-tiffs-every-page-is-converted-by-default)).

**The colour profile, exactly.** A lossy JXL stores colour as primaries and a standard curve, so a plain `djxl` gives back a generic profile. The encoder therefore carries the original profile, byte for byte, in the JXL's XMP, and the decoder puts it back:

```
Plain cjxl/djxl, lossy:    TIFF (ProPhoto) → JXL (primaries)                  → TIFF with a generic profile
Plain cjxl/djxl, lossless: TIFF (ProPhoto) → JXL (the ICC itself)             → TIFF with the original profile
With jxl-photo, both:      TIFF (ProPhoto) → JXL (+ the original ICC in XMP)  → TIFF with the original profile
```

To see that a master carries it: `exiftool -XMP-dc:Relation photo.jxl | findstr "jxlphoto-iccprofile:"`. Where it is stored and what it reveals: [the ICC copy](metadata_written.md#the-icc-copy-jxlphoto-iccprofile); why it is built this way: [design notes](design_notes.md#the-original-icc-travels-in-the-xmp).

**The metadata.** The EXIF (as stored, every tag with its own bytes, so an aperture of f/2.83 stays 2.83), the XMP as a whole block (keywords, ratings, captions, a scanner's own settings), the IPTC block (its fields copied into the XMP as well, since a JXL has no IPTC box), and a scanner's private TIFF tags and Photoshop resources block (as markers up to 4 KB each; larger ones, up to 64 MB each, in a box of the master that the decoder writes back byte for byte) ([what is copied](README_jxl_tiff_encoder.md#metadata-what-is-copied)).

**What the toolkit adds.** A record of the source (`jxlphoto-src`, `jxlphoto-srcsum`), a record of the picture data (`jxlphoto-codesum`, so a master changed on the disk later is an error and is never decoded or trusted), how it was encoded (`cjxl d=0.1 e=7`, in the processing history), and a small thumbnail box for Windows Explorer (in lossless outputs, or in every output when jxl-thumb is installed). Every field, and what it reveals about your files: [metadata_written.md](metadata_written.md).

**What a JXL cannot hold.** Photoshop layers (the JXL holds the flattened image, and the TIFF is never deleted for it), 10- and 12-bit TIFFs (refused with an error, the TIFF untouched), a Photoshop resources block or a private tag over 64 MB, images in SubIFDs and DNG private data (said per file; the TIFF is never deleted for them), XMP elements with an empty value. The full list: [what a JXL cannot hold](behavior_and_limitations.md#what-a-jxl-cannot-hold).

The TIFF that comes back is not the same file byte for byte (its compression and layout are the decoder's), but its pixels, profile and metadata are the original's.

**In a viewer.** A master may look slightly different in some viewers, and a film scan with a scanner profile can show shifted colours in the JXL while its decoded TIFF is right: [viewers](messages.md#viewers), [colours look wrong](messages.md#colours-look-wrong).

## Run it again

Run the same command, or *Repeat last job* (menu 2), whenever you export new TIFFs. The encoder's default is a sync: a TIFF is encoded again only when it is newer than its JXL (`--sync` says the same, `--overwrite` redoes everything).

- **A re-exported TIFF** is newer: its master is redone.
- **A TIFF restored from a backup** with a new date but the same bytes is skipped: the master records the TIFF's checksum, and a match counts as up to date.
- **A changed distance or effort** does not redo existing masters. Run once with `--overwrite` to rebuild them ([a master follows its TIFF](design_notes.md#a-master-follows-its-tiff-not-the-settings)).
- **A renamed or moved folder** breaks nothing on a plain sync. Re-exporting a photo after renaming its folder is refused, because the master records the old path: `--restamp-moved` (menu 5 of the wizard) fixes the record in seconds ([renamed folders and the overwrite guard](behavior_and_limitations.md#renamed-folders-and-the-overwrite-guard)).

What a re-run redoes for the masters and for the copies made from them, in one table: [what a re-run redoes](behavior_and_limitations.md#what-a-re-run-redoes).

## Get the TIFF back

**In the wizard:** New job, then `2` *Restore TIFFs from JXL masters*, the folder, a mode, review, `[d]` then `[r]`.

**On the command line:**

```powershell
# The TIFFs of one folder of masters, into another folder
py jxl_tiff_decoder.py "D:\Photos\2025\Lake trip" "D:\Restored"

# A tree of masters, a TIFF next to each JXL
py jxl_tiff_decoder.py "D:\Photos\2025\Lake trip" --mode 8

# Masters in _EXPORT\16B_JXL, TIFFs into _EXPORT\16B_TIFF
py jxl_tiff_decoder.py "D:\Photos\2025" --mode 6
```

What comes back:

- **The original profile** (the *Roundtrip* decode, chosen by itself for the encoder's masters), the EXIF, the XMP, the IPTC block and the private tags.
- **Every page at its original bit depth**, and a split multi-page TIFF as one multi-page TIFF again ([reconstruction](README_jxl_tiff_decoder.md#multi-page-tiff-reconstruction)).
- **A small JPEG preview page** on a single-page TIFF (default: on; `--no-preview` leaves it out), as Capture One writes its own TIFFs.
- TIFF compression ZIP (default: `zip`; `--compression lzw` or `none`).

**It never decodes over an original.** In mode 0 the TIFF you archived may still be beside its JXL: the decoder refuses to replace a TIFF it did not write, says `refusing to overwrite`, and keeps both. Decode into another folder (an output folder, or `--mode 1` for `converted_tiff\`). A TIFF you edited after decoding it is refused the same way ([details](README_jxl_tiff_decoder.md#original-tiff-masters-are-never-overwritten)).

The decoder reads any JXL, not only the encoder's; a JXL without the toolkit's profile copy gets the profile djxl describes ([decode modes](README_jxl_tiff_decoder.md#decode-modes)).

## Check a round trip yourself

Before you trust a whole library to the archive, check a few photos yourself. Decode a master into another folder and compare the result with the TIFF it came from:

```powershell
py jxl_tiff_decoder.py "D:\Photos\2025\Lake trip\DSC_0412.jxl" "D:\Check"

# The profile: the same description and copyright on both lines
exiftool -ProfileDescription -ProfileCopyright "D:\Photos\2025\Lake trip\DSC_0412.tif" "D:\Check\DSC_0412.tif"

# The metadata you care about, side by side
exiftool -DateTimeOriginal -Model -LensModel -Rating "D:\Photos\2025\Lake trip\DSC_0412.tif" "D:\Check\DSC_0412.tif"
```

For the pixels, ImageMagick's `compare`. Copy the original TIFF into `D:\Check` as `original.tif` and run it there; `[0]` is the first page, since the decoded TIFF also has a preview page:

```powershell
cd "D:\Check"
magick compare -metric AE "DSC_0412.tif[0]" "original.tif[0]" null:     # lossless master: prints 0 (no pixel differs)
magick compare -metric PSNR "DSC_0412.tif[0]" "original.tif[0]" null:   # lossy master: a high number, in dB
```

ImageMagick reads `[ ]` and `%` in a file name as its own syntax: for such names, compare copies with plain names. When the profile or the colours differ, the checks in order: [colours look wrong](messages.md#colours-look-wrong).

**Or let the encoder check as it writes.** `--verify-roundtrip` (in a run that does not delete) decodes every page the run writes and compares it with its TIFF page before the JXL takes its final name: identical pixels for a lossless page, the same picture (brightness and a PSNR floor that rises as the distance falls: 32 dB up to `0.1`, 25 dB up to `0.25`, 22 dB up to `0.5`, 20 dB above) for a lossy one. A page that fails is an error and gets no JXL; the log file lists each page checked (`Round-trip verified page 0`, a DEBUG line: in the log only, not on the screen). It costs about a quarter more time ([what can be turned off](speed_and_checks.md#what-can-be-turned-off)). A run with `--delete-source` makes the same check before each delete without being asked.

## Film scans and 8-bit TIFFs

Both are handled on their own, in the same run as the other TIFFs, and the run says how many it found.

- **Film scans are archived lossless** (`SCAN_DISTANCE`, default: `0`, lossless), whatever `--distance` says. A scan is a TIFF from known scanner software, with an infrared page or channel, or with neither a Software tag nor camera EXIF (what lab scans look like); a guess is said in the log, with the folders. Why: a scan can only be redone by scanning again, and a negative's later processing magnifies even a small loss. `--scan-distance same` treats scans like any TIFF; `--scan-scope raw` keeps only raw scans lossless ([details](README_jxl_tiff_encoder.md#film-scans-are-archived-lossless-scan_distance)).
- **The scanner's extras come back.** The infrared page keeps its role, SilverFast's settings and private tags travel with the master, and a SilverFast scan decoded back opens with its IR channel and dust removal recognised. Other scanner programs were not tested: **archive and decode one file first** ([scanner software](README_jxl_tiff_encoder.md#film-scans-and-their-scanner-software)).
- **Scanner profiles in a lossy encode** can make cjxl write an image about one stop too dark; the encoder tests each new profile once and leaves it out of the image data when needed (the profile still travels in the XMP). Such a JXL can show other colours in a viewer, and its decoded TIFF is right: treat the JXL as the container ([scanner profiles](behavior_and_limitations.md#scanner-icc-profiles-and-lossy-encoding)).
- **8-bit TIFFs are archived lossless at `d=0.1` and below** (`EIGHT_BIT_DISTANCE`, default: `"auto"`), because lossless is smaller for them than `d=0.05`. Above `0.1` they follow the run's distance; `--eight-bit-distance same` or a number changes it ([details](README_jxl_tiff_encoder.md#8-bit-tiffs-are-archived-lossless-at-low-distances-eight_bit_distance)).

The encode record of each master (`cjxl d=0` or `d=0.1`) says what it got.

## Deleting the TIFFs

`--delete-source` (default: off), or `[D]` in the wizard's mode step, deletes each TIFF once its JXL is written, checked and decoded back: identical pixels for a lossless master, the same picture for a lossy one. A TIFF encoded above distance 0.1, one with pages left out, with layers or with a private tag over 64 MB, one whose JXL leaves metadata out (`KEEP source (its JXL leaves metadata out: ...)`) or whose tag box or integrity record does not check, and one re-exported during the run are kept. Try it with `--dry-run` first.

```powershell
py jxl_tiff_encoder.py "D:\Photos\2025" --mode 6 --delete-source --dry-run
```

What is proven, what is never deleted, the confirmation and how to finish an interrupted run: [delete the originals safely](guide_delete_safely.md).

## After archiving

Two ways to live with the archive:

1. **Keep the TIFFs and the JXLs**, and leave the TIFF folders out of your backups to save space (most backup programs have folder filters). The JXLs are the backup; the TIFFs stay at hand for editing.
2. **Keep only the JXLs**, with `--delete-source` ([deleting the TIFFs](#deleting-the-tiffs)). Decode a TIFF back whenever you need to edit it.

Then back up what you kept. [photo-backup](https://github.com/rsilvabr/photo-backup) copies, for every folder that has an export folder, the JXL master instead of the TIFF, the RAW or camera JPEG it came from and your Capture One or NX Studio edits, and leaves out the outtakes and the copies this toolkit can make again from the master. It was written around one layout: the originals beside an export folder (`_EXPORT`, `Lightroom_Export`, any name containing "export"), the exports inside it. Run its dry run first and read what it would copy; another layout may need its settings adapted ([related projects](related_projects.md)).

From the masters you can also make lighter copies: a 16-bit sRGB JXL, JPEGs for a phone, PNGs ([guide_copies.md](guide_copies.md)). Windows Explorer shows JXL thumbnails faster and in the right colours with [jxl-thumb](https://github.com/rsilvabr/jxl-thumb) ([Explorer thumbnails](README_jxl_tiff_encoder.md#explorer-thumbnails-explorer_thumbnail---explorer-thumbnail)).

## When something goes wrong

- **A TIFF is skipped although you changed a setting.** The sync compares dates only. `--overwrite` redoes it ([skipped when you wanted it redone](messages.md#skipped-when-you-wanted-it-redone)).
- **A file is refused because its output "names another source".** Usually a renamed folder: `--restamp-moved` once, or menu 5 ([a file was refused](messages.md#a-file-was-refused)).
- **The run stops before the first file with exit code 2.** A wrong option, two TIFFs that would land on one JXL, or a temp folder the tools cannot use; the reason is on the screen ([errors at the start of a run](messages.md#errors-at-the-start-of-a-run)).
- **An ERROR for one TIFF.** A 10- or 12-bit TIFF, a damaged file, a tool that failed, a JXL whose metadata check found an unexpected difference (`metadata check: N unexpected difference(s) from the source`; nothing takes the final name, please report it). The other files go on; the run ends with exit code 1 and lists the failures again at the end. The TIFF is never touched.
- **A file named `<name>_jxlphoto-error.jxl`.** A JXL that failed its pixel check before a delete: it is kept for a look, the TIFF stays, and the next run encodes it again ([if a check fails](guide_delete_safely.md#if-a-check-fails)).
- **A TIFF kept with `Metadata left out`.** The JXL was written and is usable, but it cannot hold something the TIFF has (a private tag over the box limit, an EXIF that had to be copied tag by tag, a camera note ExifTool cannot read); the line names it and the TIFF is never deleted for it ([the messages](messages.md#metadata-check-n-differences-in-the-log)).
- **`its picture data does not match its integrity record`** when decoding a master. A bit changed on the disk, or another program rewrote the file; nothing was decoded or deleted on its word. Take the master from a backup ([a file was refused](messages.md#a-file-was-refused)).
- **The JXL looks dark or off in a viewer.** Decode it and look at the TIFF first ([colours look wrong](messages.md#colours-look-wrong)).
- **The run is slow.** The effort, the workers and the staging folder are what count ([what is worth changing](speed_and_checks.md#what-is-worth-changing), [a run seems stuck or slow](messages.md#a-run-seems-stuck-or-slow)).

## Every option

- The encoder: [settings](README_jxl_tiff_encoder.md#settings) and [options](README_jxl_tiff_encoder.md#options), each with its default.
- The decoder: [settings](README_jxl_tiff_decoder.md#settings) and [options](README_jxl_tiff_decoder.md#options).
- Every setting of every script, by theme, and the three ways to change one: [settings.md](settings.md).
- The modes and their folder names: [modes.md](modes.md).
- The wizard: [README_jxl_tools.md](README_jxl_tools.md).

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

# Keep JPEGs as JXL, and get them back

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

*This page is about the menu and the scripts. Using the window? [Find by task](README.md#i-want-to) leads to its pages.*

How to store JPEGs (camera, phone or scanned) as JXL files 12 to 20 % smaller, from which the very same JPEG comes back, byte for byte, whenever you need it.

## In short

- **What it does.** `jxl_jpeg_transcoder.py` turns each JPEG into a lossless JXL: the JPEG's own compressed data, repacked, plus what is needed to rebuild the original file (a `jbrd` box). Nothing is decoded or encoded again, so nothing is lost.
- **What you get.** A `.jxl` next to each JPEG (or in a folder of your choice), and a `checksums.md5` file beside it that records which JPEG each JXL holds.
- **Getting it back.** The same script, or libjxl's own `djxl`, rebuilds the original JPEG: same bytes, same MD5, metadata and all.
- **What stays protected.** The JPEGs stay unless you ask for a delete, and then each one goes only after its JXL has rebuilt it, byte for byte, in that run.
- **Never write into an archive's JXL**: no title, keywords, rating or anything else. The original JPEG can then not be rebuilt. Get the JPEG back, edit it, and archive it again.

| What you want | In the wizard (menu 1, New job) | On the command line |
|---|---|---|
| Archive JPEGs | task 6, *Archive JPEGs losslessly (bit-exact)* | `--force-transcode` |
| The original JPEGs back | task 7, *Get the original JPEGs back (bit-exact)* | `--decode` (or `--force-transcode --decode`) |
| A smaller, lossy JXL instead | task 8, *Re-encode JPEGs lossy* | `--force-convert` |

### Is it for you?

- **Yes**, when the JPEGs are your originals (a camera's, a phone's, a lab's scans) and you want the space back without giving up a single byte of them. Nothing about the photo changes; only the container does.
- **Yes**, for phone photos with extras (an HDR gain map, a short Motion Photo): the archive keeps the whole file ([phone photos](#phone-photos)).
- **Keep in mind** that a program that cannot open JXL needs the JPEG rebuilt first (one command, above). The saving is 12 to 20 %; for far smaller files at the cost of the original, see [lossy instead](#lossy-instead).
- **Not for** JPEGs cjxl cannot repack (CMYK, 12-bit, 4:1:1 and arithmetic-coded JPEGs, a few progressive ones, and files with more than about 4 MB after the picture, such as a Motion Photo with a long video): they stay JPEGs, with an error line each.

## Quick start

```powershell
# One JPEG: IMG_0001.jxl next to it
py jxl_jpeg_transcoder.py "D:\Photos\Wedding 2024 [final]\IMG_0001.jpg"

# A whole tree: a JXL next to every JPEG, in every subfolder
py jxl_jpeg_transcoder.py "D:\Photos\Wedding 2024 [final]" --force-transcode --mode 8

# The same into a converted_jxl folder inside each folder (mode 3), seeing first what it would do
py jxl_jpeg_transcoder.py "D:\Photos\Phone 2023 携帯" --force-transcode --mode 3 --dry-run
```

- **`--force-transcode` on a folder only archives.** Without it, the script picks the operation from each file (auto mode): JPEGs are archived, but JXLs found in the same folders are decoded to JPEG too, and PNGs are converted. For a JPEG archive, pass `--force-transcode` (the wizard does).
- **The mode** (default: `0`, the folder alone, no subfolders) decides where each JXL goes: [the transcoder's output modes](README_jxl_jpeg_transcoder.md#output-modes) and [modes.md](modes.md#folder-names-per-script).
- **A second run** skips the JPEGs that already have their JXL (the transcoder's default); `--sync` redoes those whose JPEG is newer.
- **A file that is not a JPEG** in spite of its name (a PNG saved as `.jpg`) is an error: no JXL is written, the file stays. A real JPEG cjxl cannot repack (CMYK, arithmetic coding) fails in cjxl, and stays too.
- **Effort** (`--effort`, default: `7`) changes the size a little and the time a lot; 7 is right for JPEGs.

Viewers: Windows Explorer needs a JXL thumbnail handler, and IrfanView reads the EXIF because the script writes it the way IrfanView expects ([viewers](messages.md#viewers)).

### When something goes wrong

- **`cjxl did not transcode it losslessly`**: the file is not a JPEG cjxl can repack (often another format named `.jpg`; also CMYK, 12-bit, 4:1:1 and arithmetic-coded JPEGs, a few progressive ones, and files with more than about 4 MB after the picture). It stays; rename it to its real extension, or use [lossy instead](#lossy-instead).
- **`MD5 FAIL` on the way back**: the JXL is not the file the line was written for (rewritten since, or another program's JXL). The rebuilt JPEG is removed and the JXL kept.
- **An archive or a JPEG was not deleted**: the proof was missing for that file (no line, a rebuild that gave other bytes, a file changed meanwhile; for a lossy JXL, a picture that is not the same or a JXL that leaves metadata out). The log says why on a `KEEP` line.
- Every message about archives: [messages](messages.md#jpeg-archives).

## Get the original JPEG back

```powershell
# One file: the original IMG_0001.jpg, next to the JXL
py jxl_jpeg_transcoder.py "D:\Photos\Wedding 2024 [final]\IMG_0001.jxl"

# Every archive of a tree, back next to its JXL
py jxl_jpeg_transcoder.py "D:\Photos\Wedding 2024 [final]" --decode --mode 8

# Every archive of a tree, into one folder (two JPEGs of the same name stop the run before it writes)
py jxl_jpeg_transcoder.py "D:\Photos\Wedding 2024 [final]" --decode --mode 2 "D:\Recovered"
```

- On a folder, `--decode` (the same as `--force-transcode --decode`) rebuilds archives only. A JXL there that is not an archive (a master made from a TIFF, say) is an error for that file and is left as it is. Run plain auto mode only on folders where a lossy JPEG of such a JXL is what you want.
- Each rebuilt JPEG is compared with its `checksums.md5` line: `OK [MD5 PASS]` when it is the original; `OK (no MD5 stored)`, a WARNING, when the folder has no line for it; `MD5 FAIL (output deleted)` when it is not, and the JXL stays.
- **Without this toolkit**: `djxl IMG_0001.jxl IMG_0001.jpg` from libjxl gives the same file. The script makes archives that every libjxl from 0.11 on rebuilds bit for bit ([why it needs a flag](README_jxl_jpeg_transcoder.md#an-archive-every-libjxl-rebuilds-bit-for-bit)); archives written with cjxl 0.13 by v2.30.1-rc1 or older can need a newer djxl ([known issues](known_issues.md)).

## The checksum file

Each folder that receives archives gets a `checksums.md5`, a plain text file that other tools can read too. Two lines per archive:

```
53b75f86f7c1042a38776eda47654fce  IMG_4550.jxl
7f3a91c2e58b40d6a12c9f04b6e28d51  IMG_4550.jxl.jxl-md5
```

The first is the MD5 of the original JPEG, filed under the JXL's name; the second is the MD5 of the JXL itself. Together they say "this JXL is the archive of that JPEG", which is what a delete needs.

- **A JXL rebuilds its JPEG without the file.** The lines are proof, not data: a JXL copied alone still gives its JPEG back (`OK (no MD5 stored)`). Only the deletes need the proof.
- **The lines go by file name.** A JXL moved to another folder, or renamed, leaves its line behind. Move the `checksums.md5` with the JXLs, or let a later deleting run prove the pair again by a real rebuild.
- **When a line is written.** As each JXL lands, never before it. A run stopped in between leaves a JXL without its line; the next deleting run accepts that JXL only when it rebuilds the JPEG byte for byte, then writes the line (`ADOPTED`).
- **A `checksums.md5` made by another program** (`md5sum *` in the folder) names each file by its own bytes; such a line is read as no line, with a warning.
- **Turning it off.** `--no-md5` (setting `STORE_MD5`, default: `True`) writes no lines, and a later delete of those JPEGs then keeps them. `--no-verify` (default: off) skips the comparison on recovery, and a deleting run then keeps the JXL. `DELETE_SOURCE_REQUIRE_MD5` (default: `True`) requires the line before a JPEG is deleted.

Details: [MD5 verification](README_jxl_jpeg_transcoder.md#md5-verification-transcode-only).

## Deleting the JPEGs

```powershell
# Archive a tree and delete each JPEG once its JXL is proven
py jxl_jpeg_transcoder.py "D:\Photos\2024" --force-transcode --mode 8 --delete-source

# After an interruption: also delete the JPEGs whose JXL already exists and proves itself
py jxl_jpeg_transcoder.py "D:\Photos\2024" --force-transcode --mode 8 --delete-source --delete-skipped
```

- The run asks once before it starts: type `yes` (`--delete-confirm-off`, for programs that already asked, skips it). In the wizard, task 6 with `[D]` at the mode step does the same and asks its own confirmation.
- A JPEG is deleted only after its JXL is written, passes the integrity check, has its `checksums.md5` line, and **rebuilds that very JPEG**: a real `djxl --reconstruct_jpeg` compared byte for byte with the source. djxl older than 0.12 cannot run that rebuild, and then every JPEG is kept.
- Kept too: a JPEG changed while the run worked on it, and every JPEG after a Ctrl+C.
- **The other way round** (deleting the archive after getting the JPEG back): only when the rebuilt JPEG matched its `checksums.md5` line in that same run. djxl's exit code is not taken as proof.

What each conversion of the toolkit proves before it deletes, and what is never deleted: [deleting safely](guide_delete_safely.md#what-each-conversion-proves-before-it-deletes).

## Lossy instead

When the size matters more than the original file, `--force-convert` encodes the JPEG's pixels as a lossy JXL (`--distance`, default: `1.0`):

```powershell
py jxl_jpeg_transcoder.py "D:\Photos\Old phone" --force-convert --mode 1 --distance 1.0
```

- The JPEG cannot come back from such a JXL. It is a second lossy generation of the photo, and the recompressor counts it so: [the generation guard](guide_copies.md#recompress-an-archive-smaller).
- The JXL carries the photo's EXIF and XMP, the JPEG's IPTC fields copied into its XMP (and its whole IPTC record in a marker), and the marks that tie it to its JPEG (`jxlphoto-src`, `jxlphoto-srcsum`) ([metadata written](metadata_written.md)).
- `--distance 0` on a JPEG gives the lossless archive of the sections above, with its `checksums.md5` lines.
- With `--delete-source` the run asks for the current time (`HHMM`). A JPEG is deleted only when its JXL, decoded again, is the same picture (a PSNR of at least 25 dB, or 18 dB above distance 1; this needs numpy and imagecodecs, and without them the JPEG is kept), carries its marks and everything the JXL can hold of the JPEG's metadata, and the JPEG has not changed since; one whose phone extras the JXL cannot hold is kept ([below](#phone-photos)), and so is one with a header segment the JXL does not carry (a comment, a phone's own APP segment, Photoshop resources other than IPTC), named per file ([what is left out](behavior_and_limitations.md#what-a-lossy-jpeg-or-png--jxl-leaves-out)).
- The JXL holds the JPEG's EXIF block as stored, maker notes included, also when ExifTool calls it malformed ([details](behavior_and_limitations.md#a-jpeg-with-a-malformed-exif-converted-lossy-to-jxl)).

## Phone photos

Many phone JPEGs carry more than one picture:

| What the phone adds | Lossless archive | Lossy JXL |
|---|---|---|
| An HDR gain map (Android's Ultra HDR, ISO 21496-1, Apple's) | kept: the JPEG comes back whole | not carried: the JXL holds the standard picture, the run warns, and a delete keeps the JPEG |
| A Motion Photo's video | kept up to 4.26 MB; a longer one cannot be archived (below) | not carried; a delete keeps the JPEG |
| A camera's preview images (an MPO whose index calls them "Large Thumbnail", or small images appended without an index) | kept | not carried; they are copies of the picture, so the JPEG may be deleted |
| A stereo pair, a depth map, a portrait's second image (any other image an MPF index or the XMP lists) | kept | not carried; a delete keeps the JPEG |
| A phone's own APP segments, a JUMBF/C2PA block, a comment | kept | not carried; the run names them, and a delete keeps the JPEG |
| Other data after the picture | kept, with the same limit | not carried; a delete keeps the JPEG |

**The limit for what follows the picture is 4,260,096 bytes (about 4.26 MB)**, all of it together (a gain map, the video, any other data). It is the largest number the JXL format has room for, the same in every version of libjxl. A longer video, which is common, cannot be archived: the run says so for the file (`not supported`), exits 1, and the JPEG stays as it is, also with `--delete-source`. With `--on-imperfect complete` its original is sent into the JXL's folder.

The file's content decides, not its name: a JPEG named `.png` is judged as a JPEG, and one that cannot be read is kept. JXL has a place for a gain map, but cjxl and djxl cannot write or apply one yet ([a JPEG with an HDR gain map](behavior_and_limitations.md#a-jpeg-with-an-hdr-gain-map-converted-lossy-to-jxl)). For phone photos, the lossless archive is the safe choice.

## Rotated JPEGs

A camera that was turned writes the pixels as the sensor saw them plus an EXIF Orientation tag. The lossless archive keeps both and gives back the original JPEG, Orientation included. A JXL viewer shows the archive upright.

A JPEG or PNG decoded from a lossy JXL of a rotated JPEG:

- a JPEG comes back as the camera wrote it, stored pixel order and original Orientation (`--jpeg-orientation`, setting `JPEG_ORIENTATION`, default: `original`), with no extra loss; `upright` gives turned pixels with Orientation 1, and so does a PC without ImageMagick (one warning per run);
- a PNG is always upright.

Details: [a JXL made from a rotated JPEG](README_jxl_jpeg_transcoder.md#a-jxl-made-from-a-rotated-jpeg).

## Repair archives from old versions

Versions v2.0.0 to v2.0.3 wrote marks into JPEG archives that stop the rebuild of a JPEG that already had XMP (Lightroom and Capture One exports, typically). If you archived JPEGs with one of those versions, check them once before deleting any JPEG:

```powershell
py jxl_jpeg_transcoder.py "D:\Photos\2024" --repair-jbrd --dry-run   # audit: OK / WOULD REPAIR / STILL BROKEN
py jxl_jpeg_transcoder.py "D:\Photos\2024" --repair-jbrd             # repair the ones that fail
```

A file is replaced only by a repaired copy that rebuilds; the same run also rewrites archives whose EXIF IrfanView cannot read. In the wizard: menu 7, *JPEG archives*. Every case and message: [repairing broken JPEG reconstruction](README_jxl_jpeg_transcoder.md#repairing-broken-jpeg-reconstruction---repair-jbrd).

## Every option

- The transcoder, every option and setting: [README_jxl_jpeg_transcoder.md](README_jxl_jpeg_transcoder.md).
- Every setting and flag of the four scripts, with its default: [settings.md](settings.md#deleting-and-verification).
- JPEG and PNG copies made from JXL masters: [the copies guide](guide_copies.md#jpeg-or-png-for-sharing).
- Messages about archives: [messages](messages.md#jpeg-archives).

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

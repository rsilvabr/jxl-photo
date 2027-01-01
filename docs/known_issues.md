# Known issues by version

← [JXL Photo](../README.md) · [All pages](README.md)

**Do you have to read this page?**

- **You start with the window today, on copies of a few photos:** no. Come back if a photo ever looks wrong.
- **You used *Free up space* in v3.0.0-beta1:** read [this entry](#after-free-up-space-and-a-new-name-for-the-folder-an-edited-photo-could-replace-the-originals-jxl--v300-beta1). It is about you only if that photo folder got another name since.
- **You have files that an earlier version made, or you use the menu or the scripts:** look through the headings of [the list](#the-list-newest-first). Each one names the versions it is about, the newest fault first. Under it stands which files, how to tell, and what to do.
- **You scan film:** read the two entries about a second photo of the same name. The one about `--provenance adopt` too, if you use the menu or the scripts: the window never deletes that way. Scans often carry no date, and two of one name can be taken for one photo. Give each roll a folder of its own.

Most entries are about files that versions before 3 wrote, or about options that only the menu and the scripts have. The window runs the same conversions, so an entry whose heading says "still so" can meet you there too. What the window itself cannot do yet: [its known limits](window.md#known-limits).

The rest of this page is exact rather than short: it is written to be searched.

## What is listed here

The bugs that changed **files the toolkit wrote**, not the ones that only
stopped a run, refused a file or printed something wrong. For each one: which
versions wrote such files, how to tell, and what to do. Everything else that
was fixed is in [bug_tracking_since_v1.0.md](developers/bug_tracking_since_v1.0.md). What the
window can't do yet: [its known limits](window.md#known-limits).

Only eleven of these could cost the pixels of a master, and most took an unusual setup.
[The eleven have a list of their own](#the-eleven-that-could-cost-a-master), each with a link to its
entry. All are mended in v3.0.0-beta2, three of them not in every case: the list says which.
What v3.0.0-beta2 itself still gets wrong stands under
[Still open in v3.0.0-beta2](#still-open-in-v300-beta2).
All the other entries are about metadata, a few derived
copies, scans shown wrong by other programs, a Motion Photo's video, and some
lossless JPEG archives (those of v2.0.0–v2.0.3, those made with libjxl 0.13
before v2.30.1-rc2, and lineless ones recovered with an older djxl before
v2.31.0-rc7).

Entries that name `v2.31.1-dev` and a number (or `v2.31.1-rc1`) refer to development builds that were never published. Read "before v2.31.1-devN" as "v2.31.0 and every earlier version", and "since v2.31.1-devN" as "v2.31.1 and later": the release has the fix. Only someone who ran such a build from git has files written by the versions in between, and the commands below list those too.

## Find the files a version wrote

Since v2.13.0 every file the toolkit writes records the version that wrote it
in its XMP history (`xmpMM:History`, the *SoftwareAgent* field: `jxl-photo
2.24.0 (...)`, since v2.30.0 also `with libjxl 0.12.0`). A file touched by
several versions lists each of them. To list the files a range of versions
wrote, with [ExifTool](https://exiftool.org/) (in `cmd`, from any folder):

```
exiftool -r -if "$HistorySoftwareAgent =~ /jxl-photo 2\.1[7-9]\./" -p "$Directory/$FileName" "D:\Photos"
```

The part between the slashes is a regular expression on the version:
`2\.1[7-9]\.` is 2.17.x to 2.19.x, `2\.(2[0-9]|30)\.` is 2.20.x to 2.30.x,
`2\.30\.1-rc` is the 2.30.1 test releases. Add `-ext jxl` (or `-ext jpg`) to
look at one kind of file.

Go into the folder first and type `.` instead of its name: a name with Japanese
letters typed in the command finds nothing ("No matching files"). In PowerShell
put the condition and the `-p` in single quotes.

Some files carry no history, and this command cannot find them: everything
written before v2.13.0, a **lossless JPEG archive** (its JXL must give back
the original JPEG byte for byte, so the toolkit never writes into it) and a
verbatim copy of one. The entries below say how to find those.

## Still open in v3.0.0-beta2

- **A damaged lossless JXL in which nothing is noted can look right.** That is one made
  before v2.31.1 or by another program. With changed bytes it can still open, with wrong
  pixels, and no look can tell. *Care of the archive* says of such files that nothing tells
  whether their pictures are what they were. Keep the copies of them that are in your backup.
- **Menu 6 does not look whether a JXL in which nothing is noted still opens.** It can put the
  camera data of a damaged one in order. The file then has another size, and a backup that
  goes by size and date can copy it over its good one. *Care of the archive* in the window
  opens such files first, and leaves out those that do not open.
- **Not every JPEG archive of v2.0.0 to v2.0.3 can be mended.** Of 53 JPEGs packed with
  v2.0.3 for a test, 26 did not come back. The JXLs open as always, but IrfanView does not show
  their camera data. Keep those JPEGs if you still have them.
- **Two events that take each other's names are not noticed.** Both names are still there, so
  *Sync* asks nothing and makes their JXLs again, and each JXL folder then holds the files of
  both events. No photo is lost. Before the next *Sync*, give the two JXL folders their new
  names yourself in Explorer.
- **A photo edited before an event's new name was finished** can be refused at every *Sync*:
  *Sync* was closed or ended while it wrote down the new name, and the photo was exported again
  before you pressed *Finish*. Its two JXLs, the master and the copy, keep the older picture.
  Move both to another folder, and *Sync* makes them from the photo as it is now.
- **A copy can keep the folder's old name in its note:** it was open in another program or
  read-only while the new name was written, or you renamed the JXL folders yourself and then used
  *Write down the new name* or menu 5, which write into the masters only. Nothing is wrong until
  you edit that photo: then the copies step refuses this one copy, names it, and ends with exit
  code 1. Move that copy to another folder, and *Sync* makes it again.
- **After tiff-workflow made a TIFF smaller, *Free up space* offers it and then keeps it.** The
  look asks which photo a JXL was made from, and only the press reads the whole TIFF: its bytes
  are others now, so it stays, with "provenance check failed". Nothing is lost.
- **A TIFF of several pages from `tools/get_tiffs_back.py`,** put where its original was, is taken
  for a new export: its JXLs are made again from their own picture. Without loss that changes
  nothing; a lossy one is compressed once more. Use *Get the TIFF back* or menu JXL → TIFF for
  such scans, or keep these TIFFs in another folder.
- **Behind a link that leads out of the library (a junction, a symbolic link) modes 6 and 7 convert
  nothing:** the link is named, and a run that finds photos behind it ends with exit code 1 until the
  link is left out with `--link leave`. These photos need a run of their own with the link as the
  folder. **A library whose folder of results, such as
  `16B_JXL`, is a link can't be converted in these modes**
  ([the rule](modes.md#modes-6-and-7)). Up to v3.0.0-beta1 such links brought in photos of other
  folders: [who is concerned](#modes-6-and-7-took-the-photos-behind-a-link-that-leads-out-of-the-export-folder--up-to-v300-beta1).
- **The other modes that look into subfolders (2, 3, 4, 5 and 8) still go through junctions and
  through disks mounted in a folder:** a photo behind one is taken under the link's name, and a run
  that deletes its sources counts it among them. A folder that is a symbolic link (`mklink /D`)
  they do not enter, and they do not say so.
- **Scans that name no moment** can be taken for one another:
  [what stays open](#a-second-photo-of-the-same-name-replaced-the-first-ones-jxl--all-versions-up-to-v2312-1128-1129).

## The eleven that could cost a master

What it took for each to happen, newest first as in the list below. The link leads to the entry: which files, how to tell, what to do.

1. [A link in an export folder](#modes-6-and-7-took-the-photos-behind-a-link-that-leads-out-of-the-export-folder--up-to-v300-beta1): a junction inside an export folder, with the overwrite guard off and the master's original gone. Mended in v3.0.0-beta2.
2. [An edited photo after *Free up space*](#after-free-up-space-and-a-new-name-for-the-folder-an-edited-photo-could-replace-the-originals-jxl--v300-beta1): originals set aside by v3.0.0-beta1, their folder renamed, and one of them edited there since. Mended in v3.0.0-beta2, **not in every case:** the entry says what is still so.
3. [A JXL of another program](#a-jxl-of-another-program-encoded-again-from-the-tiff-that-came-back-from-it--up-to-v300-beta1): it lay beside the TIFF that came back from it. Mended in v3.0.0-beta2, **for as long as the TIFF is not edited.**
4. [Very dark scans](#--provenance-adopt---delete-skipped-can-delete-a-very-dark-scan-whose-jxl-is-another-photos--before-v300-beta2): `--provenance adopt` with `--delete-skipped`, over very dark scans that share names with others. Mended in v3.0.0-beta2.
5. [Another photo under the same path](#a-second-photo-of-the-same-name-replaced-the-first-ones-jxl--all-versions-up-to-v2312-1128-1129): saved under the path of one that a run had archived and deleted (#1128). Mended in v2.31.3 and further in v3.0.0-beta2, **not in every case:** the entry says what is still open.
6. [A reduced TIFF beside its master](#a-master-replaced-by-a-smaller-copy-made-from-it--before-v2313-1111-1113): a reduced copy left there, then an ordinary run (#1111). Mended in v2.31.3.
7. [A reduced JPEG or PNG beside its master](#a-master-replaced-by-a-smaller-copy-made-from-it--before-v2313-1111-1113): the same with a JPEG or PNG (#1113). Mended in v2.31.3.
8. [A reduced decode to TIFF](#a-master-deleted-behind-a-reduced-decode-to-tiff--before-v2311-dev7-801): then a deleting decode run with `--delete-skipped` (#801). Mended in v2.31.1.
9. [A JPEG archive named like the TIFF's output](#a-jpeg-archive-stamped-by-the-encoders---provenance-adopt--before-v2311-dev7-799): `--provenance adopt` over it (#799). Mended in v2.31.1.
10. [A PNG export retouched in place](#originals-deleted-that-the-new-file-did-not-hold-whole--before-v2310-rc8-747-749-750): a 16-bit one, then a deleting export run with `--delete-skipped` (#747). Mended in v2.31.0.
11. [Archives older than v2.0.0](#a-burst-frame-stamped-as-another-photos-archive-by---provenance-adopt--before-v2310-rc7-732): `--provenance adopt` over them (#732). Mended in v2.31.0.

## The list, newest first

### Modes 6 and 7 took the photos behind a link that leads out of the export folder — up to v3.0.0-beta1

**What:** modes 6 and 7 take what lies in an export folder. A junction in there (made with
`mklink /J`) that leads to another folder of the library, such as
`Trip\_EXPORT\next` to the event `Zoo`, was followed: the originals of `Zoo` counted as exports of
`Trip`. Their JXLs went into `Trip\_EXPORT\16B_JXL`, and **a run that deletes its sources deleted
those originals**, TIFFs and JPEGs. Each had its own proven JXL first, in the wrong folder. With the
overwrite guard off, such a photo could also be written over a master of its name. Seen in v2.31.3 and
v3.0.0-beta1. A folder that is a symbolic link was never entered.
**Which files:** only with such a link, made by hand. Whether a photo was taken depended on the order of
the names and on the Python that ran the scripts: up to Python 3.12 mostly the folders that come after
the export folder, from 3.13 on those before it.
**How to tell:** list the links of the library in `cmd`: `dir /s /al D:\Photos`. One that stands inside an
`_EXPORT` folder is of this kind. Then look for JXLs in that export folder that are not its photos.
**What to do:** take the link away (`rmdir` on it removes the link, not what it leads to). JXLs in the
wrong folder can be moved by hand, or turned back into TIFFs or JPEGs.
**The other way round:** a junction beside the events that leads straight into an export folder, such as
`Best` to `Trip\_EXPORT\TIFF16`, hid those photos from modes 6 and 7. They were not converted, and
nothing said so. Nothing was deleted.
v3.0.0-beta2 goes through no link in modes 6 and 7: each is named, nothing behind one is deleted or
replaced, and the hidden photos are converted where they lie ([the rule](modes.md#modes-6-and-7)).

### After *Free up space* and a new name for the folder, an edited photo could replace the original's JXL — v3.0.0-beta1

**What:** *Free up space* notes which originals left, so that no later run writes over their
JXLs, which can be all that is left of them. v3.0.0-beta1 went by the place each original had
left. In a folder with another name that place was another one, and nothing protected those JXLs
any more: a sync could write the JXL of an edited photo over them, exit 0.
**Which files:** all of this together:
- originals taken out with *Free up space* of v3.0.0-beta1, and their photo folder renamed since,
  or a copy of it used;
- TIFFs of them that came back into it, for example from another disk, and one that was edited;
- photos in which no camera wrote the capture time, as in most scans;
- the new name written into the masters before that edit (menu 5, `--restamp-moved`), or a
  preset with the overwrite guard off. With neither, the edited photo was refused, and both files
  stayed.

If one of these is missing, your files are not concerned.
**How to tell:** only photos you edited in such a folder. Open the JXL: one that was replaced
shows the edited picture.
**What to do:** look in `jxl-photo set aside` at the top of the drive: an original that was not
deleted for good is still there, whole. Copy it into a folder of its own and convert it there. If it
was deleted, only a backup of the JXL from before that sync has it.
v3.0.0-beta2 knows these photos by their bytes too, under any name of the folder, also those that
v3.0.0-beta1 set aside. An edited one is refused, and both files are named.
**Still so:** where a camera wrote the same capture time in both, the edited photo replaces the JXL,
as after every new export. And a run on another computer, or of another Windows user, does not know
of originals whose folder in `jxl-photo set aside` is gone
([the rule](behavior_and_limitations.md#another-photo-of-the-same-name)).

### A JXL of another program encoded again from the TIFF that came back from it — up to v3.0.0-beta1

**What:** a TIFF made from a JXL of cjxl, ImageMagick or another program lay where a TIFF → JXL run
looks, beside that JXL. The run took it for a newer version of the photo and wrote its own JXL over
the first one, exit 0: compressed once more, and a lossless one became lossy in a run at 0.1.
**Which files:** JXLs that jxl-photo did not make. All of them up to v2.31.3; with v3.0.0-beta1 only
photos stored turned, such as many upright ones, and JXLs that got a small picture for Explorer from
menu 6 after the TIFF was made.
**How to tell:** this lists the masters that were made from a TIFF of the decoder. The TIFFs you
edited and archived on purpose are among them. In `cmd`:

```
exiftool -r -ext jxl -if "$HistoryParameters =~ /jxl_tiff_decoder/ and $HistoryParameters =~ /jxl_tiff_encoder/" -p "$Directory/$FileName" "D:\Photos"
```

In PowerShell:

```
exiftool -r -ext jxl -if '$HistoryParameters =~ /jxl_tiff_decoder/ and $HistoryParameters =~ /jxl_tiff_encoder/' -p '$Directory/$FileName' 'D:\Photos'
```

**What to do:** the picture is there, with one more loss at most. If you want the first JXL, take it
from a backup. v3.0.0-beta2 leaves it as it is, for as long as the TIFF is not edited.

### Menu 6 could hide the camera data of another program's JXL from IrfanView — up to v3.0.0-beta1

**What:** the small picture for Explorer went before the image, and the camera data that stood behind
the first piece of it were then too far back for IrfanView. They are still in the file, whole, and
other programs read them.
**Which files:** JXLs of other programs with uncompressed camera data (seen with
`cjxl --compress_boxes=0`) that got a small picture from menu 6 or
`--refresh-explorer-thumbnails`. JXLs of jxl-photo are not concerned.
**How to tell, and what to do:** *Settings*, *Care of the archive*, *Look now* counts the JXLs that do
not show their camera data in IrfanView, and puts them in order. Or menu 6 of v3.0.0-beta2 with its
first answer. Nothing is compressed again.

### A JPEG exported again, and its run ended in the middle: no JXL in its place — v3.0.0-beta1

**What:** `--new-export replace` sets the older JXL aside right before the new one takes its place. A
run that was ended just between the two (a power cut, a program ended from outside) left the place
empty. The next run made the new JXL. But if the JPEG was gone by then, nothing said that its older
JXL lies apart.
**Which files:** only photos packed with that option, which is off by default. The older JXL is whole,
in `jxl-photo set aside`, in a folder whose name ends in `older JXLs, keep`.
**What to do:** run the same command once with v3.0.0-beta2. It puts such a JXL back and says
`PUT BACK`, or names it with the reason why it can't.


### `--provenance adopt --delete-skipped` can delete a very dark scan whose JXL is another photo's — before v3.0.0-beta2

**What:** `--provenance adopt` takes an old JXL without a record for the archive of the
TIFF of its name when the two pictures are near enough (35 dB). Two very dark pictures
are that near whatever they show. With `--delete-source --delete-skipped` the TIFF is
then deleted, exit 0, and the JXL that stays is another photo's.
**Which files:** all of this together: scans that are almost black (a linear negative,
nothing brighter than some 5 % of white), lossy JXLs without a record (made before
v2.0.0, or by another program), new scans under the names of the old ones, and those
three options chosen together, in a command or among the menu's advanced options. In a
test all 6 of 6 such TIFFs were deleted at 4 % brightness, 1 of 6 at 7 %, none at 15 %.
A lossless JXL must be the same pixel by pixel and is safe. The window never deletes
this way, and a run without `adopt` does not take such a JXL for the TIFF's archive.
**How to tell:** the log of that run names each TIFF it deleted. Open a JXL made that
way: it shows its own photo, not the scan that was deleted.
**What to do:** do not use `--provenance adopt` on very dark scans, also not without a
delete: it marks the JXL as the TIFF's, and later runs trust that mark. Keep those TIFFs.
One that was deleted comes back only from a backup. v3.0.0-beta2 also asks that every
part of the picture is the same, its grain included; what it cannot prove it refuses,
both files named. It asks that again before it deletes a TIFF for a JXL an earlier
version marked, or `--no-adopt-scan`. So from v3.0.0-beta2 on an old mark does no more
harm; do not run `--delete-skipped` with an earlier version over such JXLs.

### A 16-bit photo above some 178 megapixels is not converted — all versions up to v2.31.3 (#1147)

**What:** cjxl does not take a picture that reaches it in one piece of 1 GiB or more. The
photo ended with `cjxl: Getting pixel data failed`, an error of the run (exit code 1),
with libjxl 0.11.2, 0.12.0 and 0.13.0 alike. No JXL was written, and the photo stayed,
also in a run that deletes: no file is wrong. It stands here because such a photo may be
missing among your masters.
**Which files:** 16-bit colour TIFFs from some 178 megapixels on (stitched panoramas,
large scans); with a fourth channel from some 134; 16-bit grey ones from some 537, 8-bit
colour ones from some 358.
**How to find them:** the end of each run names them with those words, and since v2.31.2
so does `jxlphoto_not_perfect.txt` in the destination folder.
**What to do:** run the folder again with v3.0.0-beta1 or later.

### A copy of a scan gives a TIFF with wrong colours — with libjxl 0.11, before v2.31.3 (#1144)

**What:** some profiles, a scanner's or one with table curves, have no short form in
JPEG XL. The recompressor treats a JXL with such a profile with care, but did not
recognise it with libjxl 0.11 on the PATH: it encoded the file straight, exit 0, no
warning. The new JXL looks right in a viewer. The TIFF or JPEG that jxl-photo makes
from it does not: too dark, with other colours.
**Which files:** JXLs the recompressor wrote with libjxl 0.11 (neither resized nor
converted to another profile), from a JXL that holds such a profile whole. When that one
was lossy, a run in place replaced it too. A lossless master in place was never
replaced: the pixel check refused it. sRGB, Adobe RGB, ProPhoto and other profiles with
a plain curve are not concerned, nor are masters from TIFFs. (ImageMagick's own
`sRGB.icc` has tables, and is.)
**How to find them:** this lists what the recompressor wrote with libjxl 0.11 since
v2.30.0; look for the scans among them. In `cmd`:

```
exiftool -r -ext jxl -if "$HistoryParameters =~ /jxl_recompressor/ and $HistorySoftwareAgent =~ /libjxl 0\.11/" -p "$Directory/$FileName" "D:\Photos"
```

In PowerShell:

```
exiftool -r -ext jxl -if '$HistoryParameters =~ /jxl_recompressor/ and $HistorySoftwareAgent =~ /libjxl 0\.11/' -p '$Directory/$FileName' 'D:\Photos'
```

**What to do:** make those copies again from their masters with `--overwrite`. When
the file is all there is, the picture in it is still whole: libjxl's own
`djxl photo.jxl photo.png` gives it with the right colours.
Since v2.31.3 a copy of a lossless master is right with libjxl 0.11 too, and a lossy JXL
that holds its profile whole is an error there; the source stays.

### A smaller copy of a turned photo lies on its side — with libjxl 0.11, before v2.31.3 (#1140)

**What:** cjxl 0.11 reading a JXL drops the orientation in its picture data. The
recompressor wrote the copy of such a photo lying on its side (or mirrored), exit 0.
**Which files:** copies the recompressor made (JXL to JXL, neither resized nor
converted to another profile) of photos that came from a turned JPEG, by a run with
libjxl 0.11. libjxl 0.12 and 0.13 are right, and masters from TIFFs are not concerned.
In a run that deletes or replaces, the pixel check caught it: the source stayed.
**How to tell:** look at the copies of upright photos; since v2.30.0 their History
says `with libjxl 0.11`.
**What to do:** make those copies again with libjxl 0.12 or newer and `--overwrite`.
Since v2.31.3 such a photo is an error with libjxl 0.11.

### Copies below distance 0.05 made again at each change of libjxl — with 0.11 on the PATH

**What:** the recompressor compares a copy's recorded distance with what the installed
cjxl can encode. With libjxl 0.11 and 0.12 or newer taking turns on the PATH, copies
asked for below 0.05 are made again at each change, and the newer one puts the coarser
file (0.05) in the place of the finer. Masters are never made again for it.
**What to do:** choose libjxl 0.11.2 in the setup instead of putting it on the PATH: it
is offered for masters only, and this cannot happen.

### A second photo of the same name replaced the first one's JXL — all versions up to v2.31.2 (#1128, #1129)

**What:** a run that deletes archived `Scans\0001.tif`; later another photo was
saved under the very same path (a roll that starts again at 0001, a second camera
body, a counter past 9999), and the next run encoded it over the first one's JXL,
its only copy, exit 0. The guard against foreign files compares paths, and the
path was the same. With an older date the second photo was called "up to date"
and has no JXL. The same in the transcoder (JPEG or PNG converted with
`--force-convert`), the recompressor and the decoder.
**Which files:** only where a run deleted the sources, or a TIFF was replaced by
hand, and names were used again under one path.
**How to tell:** the JXL cannot tell afterwards: it is a whole archive of the
second photo. A dry run of v2.31.3 over a folder lists the photos that are there
and have no JXL of their own, when they name another capture time than it.
**What to do:** nothing brings the first photo back but a backup. v2.31.3 refuses
the second one ([another photo of the same name](behavior_and_limitations.md#another-photo-of-the-same-name)).
**Still so:** two cameras that took a photo in the same second under one name: the
newer one replaces the older one's output. Keep each camera in its own folder.
**Before v3.0.0-beta2 (v2.31.3 and v3.0.0-beta1):** scans that show the same film edge,
in a run that deletes its sources, or of two different days in any run; and two rolls
that were given the same times by a rule (midnight and one second a frame), in a run
that deletes, or where the window's *Free up space* took the originals out. The refusal
went by how alike the two pictures are, and a wide dark edge makes most scans alike: of
12 scans under the names of 12 archived ones, 6 were written over, exit 0. From
v3.0.0-beta2 on such an output is written over only by a file that is proven to be its
photo ([what proves it](behavior_and_limitations.md#what-proves-that-an-output-is-this-photos)).
**An ordinary sync, scans without a date or with the same one — before v3.0.0-beta2, for
JXLs made since:** when an earlier run deleted the originals and new scans take their
names, the sync wrote the new JXLs over the old ones, with an edge or without: 12 of 12,
exit 0. A JXL that v3.0.0-beta2 or newer makes in a run that deletes remembers it
([the mark](metadata_written.md#markers-in-xmp-dcrelation)), and a sync asks for the same
proof there.
**Still open:** JXLs made before v3.0.0-beta2; originals you deleted by hand, or with a
later `--delete-skipped` run: nothing in the files can tell. The run says at its end how
many JXLs it made again from files without a camera's time. Keep each roll in its own
folder or give every scan a name of its own.

### A second photo of the same name was "up to date" and has no JXL — before v3.0.0-beta2

**What:** two folders whose files have the same names (two rolls from 0001 on, a colour
and a black-and-white export) converted into **one** output folder. When their capture
time was the same, or one of them named none, the second photo was skipped as "up to
date", exit 0. It was in no JXL, JPEG or PNG, and nothing said so but, for TIFFs, a line
about another folder. No file was changed or deleted.
**Which files:** scans, JPEGs without EXIF, two versions of one shot; all scripts but the
decoder. Photos of a camera with two different times are named since v2.31.3.
**How to tell:** run the same command with v3.0.0-beta2 or newer and `--dry-run`: each
such photo is named (`NOT ARCHIVED`). At most 12 folders are compared in a run; the log
says how many were not.
**What to do:** give those files other names, or each folder an output folder of its own,
and run again.
**Still open:** a photo saved under the **very path** of an older one, with a file date
older than its JXL; a single other photo in a renamed folder of more than three files,
where the one that is compared is right; copies that are resized, sharpened or in other
colours, which name no master (they can be made again).

### A rare maker note under a folder with a `%` in its name: no TIFF from the decode — still so in v2.31.3

**What:** ExifTool repairs a few maker notes a little whenever it copies them (seen
with a Ricoh Caplio's). For a path with a `%` the decoder copies the metadata in
two steps, the note is repaired twice, and the decoder calls it damaged: `the
maker note has the JXL's size but bytes other than its moved offsets differ`,
exit 1, no TIFF.
**The JXL is whole, and nothing is deleted.** Other cameras' notes are not
concerned.
**What to do:** move or copy the JXL to a folder without a `%` in its path, or
rename the folder, and decode it there.

### A TIFF with a camera's maker note that no decode brings back — v2.31.1 and v2.31.2 (#1133, #1134)

**What:** two kinds of TIFF were archived whole, and `--delete-source` could
delete them, but their JXLs did not decode to a TIFF:
- the first page has a camera's maker note (Canon's kind, Nikon's) and a later
  page an EXIF of its own: `page 1: MakerNotes 37500 added (a maker note the
  source did not have)`, exit 1, with or without `--exiftool-ignore-minor`.
  **v2.31.3 decodes the same JXLs**, every tag back;
- the maker note is one ExifTool cannot read (damaged, or another program's):
  the decode needs `--exiftool-ignore-minor`, and for a damaged note under a
  Canon name not even that helps. v2.31.3 keeps such a TIFF.

**The JXLs are whole:** every page, its picture and its EXIF are in them, and
nothing is deleted by a failed decode. Keep them.
**Which files:** rare. None was seen from a scanner or a camera.
**What to do:** decode the first kind with v2.31.3. For a damaged Canon note whose
TIFF is gone, `djxl` or a PNG export gives the picture; the note itself stays in
the JXL.

### SilverFast's maker note left out, or a scan that needs a flag to come back — before v2.31.3 (#1118, #1119)

**What:** SilverFast writes a small maker note of its own into its scans.
When a program has put the camera's name into such a TIFF
(film-metadata-injector's `camera_make`, say), ExifTool takes the note for that
camera's under some names: among others Canon, Nikon, Minolta, Sony,
Hasselblad, Sigma and Asahi (the list is ExifTool's and changes with its
version). Then:
- a note that sits past the first 60 KB of the TIFF (a large profile or XMP
  before it is enough) did not reach the JXL. The run said so (`Not carried`)
  and kept the TIFF, with `--delete-source` too, but the JXL itself has no mark
  of it;
- one that sits before that is in the JXL whole, and only the decode failed:
  `METADATA COPY FAILED`, no TIFF without `--exiftool-ignore-minor`.
  v2.31.3 decodes the same JXL without the flag;
- a note on a later page, or one on the first page of a TIFF whose later page
  has an EXIF of its own, is in the JXL, but v2.31.1 and v2.31.2 cannot decode
  such a group at all, whatever the name, with or without the flag. v2.31.3
  decodes it.

The picture and everything else of the file are right in every case.
**Which files:** scans archived after a camera's name was written into them.
A scan as SilverFast saves it was never affected.
**How to tell the JXLs without the note:** in one that has it, ExifTool shows
the note or warns about it, so it is not listed; a scan that never had one is
listed too (harmless). In `cmd`:

```
exiftool -r -ext jxl -if "$Software =~ /SilverFast/ and $Make and not $Warning and not $MakerNoteUnknownBinary" -p "$Directory/$FileName" "D:\Photos"
```

In PowerShell:

```
exiftool -r -ext jxl -if '$Software =~ /SilverFast/ and $Make and not $Warning and not $MakerNoteUnknownBinary' -p '$Directory/$FileName' 'D:\Photos'
```

**What to do:** the TIFFs are still there: encode those folders again with
`--overwrite`; the new JXLs hold the note, and a deleting run then lets the
TIFFs go. The other two kinds need nothing.

### A master replaced by a smaller copy made from it — before v2.31.3 (#1111, #1113)

**What:** a TIFF decoded from a JXL with less than it holds (`--depth 8`,
`--none`, `--matrix`, `--basic` with another profile) and left where the
original TIFF was, was taken by the next TIFF → JXL run for a newer version
of the photo and encoded over that JXL, exit 0. A resized or converted JPEG or
PNG export beside its JXL did the same in the transcoder. The JXL is then the
smaller copy, and the picture it held is gone.
The recompressor did it one step later (#1123): with the masters in its own
output folder, a copy archived where the master had been was recompressed over
it.
**Which files:** masters in modes 0, 4 and 8, or in any folder where the copy
took the original's place, when an encoding run followed the decode over the
same folders. The first command below finds the recompressor's 8-bit ones too.
**How to tell:** four commands, each lists candidates. As printed they are for
`cmd`; in PowerShell they would answer "0 image files read" with no error, so
use the four at the end.

An 8-bit master of a 16-bit picture:

```
exiftool -r -ext jxl -if "$Relation =~ /jxlphoto-depth:8\b/ and $Relation =~ /jxlphoto-origin:(tiff16|png16)/ and $Relation !~ /jxlphoto-(thumb|derived)/" -p "$Directory/$FileName" "D:\Photos"
```

A JXL made from an export of a JXL:

```
exiftool -r -ext jxl -if "$HistoryParameters =~ /from image\/jxl to image\/(png|jpeg)/" -p "$Directory/$FileName" "D:\Photos"
```

Every master made from a decoded TIFF, good retouches included, to look
through for a `--basic` or `--matrix` decode:

```
exiftool -r -ext jxl -if "$HistoryParameters =~ /jxl_tiff_decoder/" -p "$Directory/$FileName" "D:\Photos"
```

One replaced by a `--none` decode has no sign of its own: it is among the
masters without a recorded profile, beside scans that never had one:

```
exiftool -r -ext jxl -if "$HistoryParameters =~ /jxl_tiff_encoder/ and $Relation !~ /jxlphoto-iccprofile/" -p "$Directory/$FileName" "D:\Photos"
```

The same four in PowerShell (single quotes):

```
exiftool -r -ext jxl -if '$Relation =~ /jxlphoto-depth:8\b/ and $Relation =~ /jxlphoto-origin:(tiff16|png16)/ and $Relation !~ /jxlphoto-(thumb|derived)/' -p '$Directory/$FileName' 'D:\Photos'
exiftool -r -ext jxl -if '$HistoryParameters =~ /from image\/jxl to image\/(png|jpeg)/' -p '$Directory/$FileName' 'D:\Photos'
exiftool -r -ext jxl -if '$HistoryParameters =~ /jxl_tiff_decoder/' -p '$Directory/$FileName' 'D:\Photos'
exiftool -r -ext jxl -if '$HistoryParameters =~ /jxl_tiff_encoder/ and $Relation !~ /jxlphoto-iccprofile/' -p '$Directory/$FileName' 'D:\Photos'
```

**What to do:** restore the master from a backup, or encode the original TIFF
again if it still exists; the smaller JXL holds nothing more to recover.

### An encode record that names a distance cjxl could not encode — before v2.31.2 (#1018)

**What:** cjxl 0.12 and newer encode every lossy distance below 0.05 as
0.05 (the run said so: `--distance 0.01 behaves exactly like 0.05`), but the
JXL's encode record named the distance asked for: `cjxl d=0.01`. The pixels
are those of a d=0.05 encode; only the record is wrong. The encoder, the
recompressor and the JPEG transcoder all wrote it that way.
**Which files:** lossy JXLs written with a distance from 0.01 to 0.049 by a
toolkit version that ran libjxl 0.12 or newer (the *SoftwareAgent* of the
History says `with libjxl 0.12` or `0.13` since v2.30.0). With libjxl 0.11
the distances 0.02 to 0.04 were real and their records are right.
**How to tell:**

```
exiftool -r -ext jxl -if "$HistoryParameters =~ /cjxl d=0\.0[1-4]\d* e=/" -p "$Directory/$FileName" "D:\Photos"
```

**What to do:** nothing is needed. The recompressor reads such a record as
the floor of the cjxl it runs, an existing derivative is not made again for
it, and `MASTER_MAX_DISTANCE` judges it as the distance that cjxl encodes it
at: an old `d=0.01` record and a new `d=0.05` one of the same encode get the
same answer (under a limit below 0.05 with libjxl 0.12 or newer, both TIFFs
are kept). The entry stays as it is: a later encode appends its own
entry and never rewrites an older one. A cjxl whose version cannot be read
gets no guessed floor in the record: the distance asked is written.
Since v2.31.2 the floor is known only for the libjxl versions measured
(0.11: 0.01; 0.12 and 0.13: 0.05); any other version records the distance
asked too, and a record is judged at the floor of the libjxl its History
entry names, at the cautious 0.05 when it names none (written while the
version could not be read, before v2.30.0) or an untested one (#1025,
#1027): such a TIFF is kept under a limit below 0.05 by every cjxl.

### A delete refused for an output an earlier version wrote: the check is cautious on purpose — v2.31.1

**What:** before a run deletes a source, it reads the output back and
compares its metadata with the source's, tag by tag, and keeps the source
over any difference it cannot prove harmless. That is on purpose. For an
output an earlier version wrote, whose original you kept and that a run of
this version finds again (`--delete-skipped`, `--provenance adopt`), the
check may refuse the delete over a difference that is technically minimal.
The known cases:

- a TIFF's thumbnail page that the earlier version left out of the JXL
  without recording it (`pages count changed`);
- a later page of a multi-page TIFF whose JXL got tags with page 0's values
  (`Make`, `Model`, `Orientation`, `Software`... shown as `added`);
- a PNG whose JXL lacks only the toolkit's mark of the PNG's layout
  (`PNG chunk layout lost`);
- a JPEG's or a PNG's colour profile kept in the JXL as a colour encoding
  rather than as the profile's bytes (the same colours, without the
  profile's own bytes).

A refused delete keeps the source: nothing is lost, and the `KEEP` line
says which difference held it.
**Which files:** outputs written by v2.31.0 and earlier versions. This
version writes none of these differences.
**How to tell:** the run's `KEEP` lines name the difference
([the messages](messages.md#metadata-check-n-differences-in-the-log)).
**What to do:** to delete such a source anyway, back it up first, run the
same conversion again with this version and `--overwrite`, so the output is
written again and checked as it is written, then delete the source
(`--delete-source` in that run, or `--delete-skipped` in a later one).

### A TIFF decoded from a lossy JXL that keeps its profile in its codestream only — before v2.31.1-dev24 (#1007)

**What:** the decoder wrote a TIFF from a lossy JXL that holds its colour
profile only as a blob in its codestream (no copy in its XMP) as djxl gives
such a file: its numbers in **linear sRGB**, tagged with djxl's linear sRGB
profile (`RGB_D65_SRG_Rel_Lin`), not in the photo's own profile. A program
that reads profiles shows the colours about right, but the TIFF is not the
JXL's picture in the JXL's colour space, and colours outside sRGB are cut.
Such JXLs are the transcoder's lossy JXLs of a JPEG or PNG with a profile of
its own that libjxl cannot describe in its terms (a phone's display profile,
a camera's or a scanner's own RGB profile). A decode with `--delete-source`
deleted the JXL after it.
**Which files:** the TIFFs the decoder wrote from such a JXL, every version
up to v2.31.1-dev23 (v2.31.0 included; measured on both).
**How to tell:** in `cmd`:

```
exiftool -r -ext tif -if "$ICC_Profile:ProfileDescription eq 'RGB_D65_SRG_Rel_Lin' and $HistorySoftwareAgent =~ /^jxl-photo /" -p "$Directory/$FileName" "D:\Photos"
```

**What to do:** if the JXL is still there, decode it again with this version
(`--overwrite`): the TIFF then holds the photo's own profile. If the JXL is
gone, the TIFF is still a usable copy of the picture in sRGB; the original
JPEG or PNG, if you kept it, is the better source.

### A PNG copy holding its metadata twice, and a copy of a JPEG archive without its profile's bytes — before v2.31.1-dev24 (#1002, #1003)

**What:** a PNG the transcoder made through ImageMagick (a colour
conversion or a resized copy) held, next to its real EXIF and XMP, a text
chunk for every property ImageMagick had read (`exif:Make`, `xmp:...`,
`crs:...`) and an `orNT` chunk: the same values a second time, which some
programs show as text fields and which a later edit of the EXIF does not
change. Separately, a recompressed copy of a lossless JPEG archive
(`--jbrd-policy convert`: a re-encode or a smaller copy) whose JPEG had a
colour profile that libjxl can describe in its own terms (sRGB, Adobe RGB,
Display P3...) kept that colour but not the profile's bytes (its name, its
version). The pictures and their colours are not concerned.
**Which files:** the PNG copies made by the transcoder, and the copies of a
JPEG archive made by the recompressor, of every version up to
v2.31.1-dev23 and of v2.31.1-rc1.
**How to tell:** in `cmd`, the PNG copies (one without the extra chunks,
from a photo whose metadata ImageMagick read nothing of, is listed too):

```
exiftool -r -ext png -if "$HistoryParameters =~ /jxl_jpeg_transcoder:/ and $Relation =~ /jxlphoto-derived:/ and $HistorySoftwareAgent =~ /jxl-photo (2\.(1\d|2\d|30)\.\S+|2\.31\.0\S*|2\.31\.1-(dev(\d|1\d|2[0-3])|rc1)) /" -p "$Directory/$FileName" "D:\Photos"
```

and the recompressed copies of a JPEG archive without a profile copy (one
whose JPEG had no profile is listed too; nothing is missing there):

```
exiftool -r -ext jxl -if "$Relation =~ /jxlphoto-origin:jpeg/ and $Relation !~ /jxlphoto-iccprofile:/ and $HistoryParameters =~ /jxl_recompressor:/ and $HistorySoftwareAgent =~ /jxl-photo (2\.(1\d|2\d|30)\.\S+|2\.31\.0\S*|2\.31\.1-(dev(\d|1\d|2[0-3])|rc1)) /" -p "$Directory/$FileName" "D:\Photos"
```

**What to do:** nothing is needed for the picture. Make the copy again
from its JXL (or the JPEG archive) with `--overwrite` to have it without
the duplicates, or with the profile's bytes.

### A master with a tag box, decoded or exported by an older version — any version up to v2.31.1-dev22 (#987, #991)

**What:** since v2.31.1-dev23 a TIFF page's large private tags and its
Photoshop block over 4 KB (Photoshop's and Lightroom's, with their preview)
ride in a box of their own in the master (the *tag box*), named by a
`jxlphoto-tagbox` mark in its XMP. A version up to v2.31.1-dev22 does not
know that box: its decoder writes a TIFF without those tags, and its
`--delete-source` deletes the master all the same; its transcoder's 16-bit
PNG export can delete the master too, and its recompressor re-encodes the
master without checking the box. The box is then gone with the master.
**Which files:** masters written by v2.31.1-dev23 or later from a TIFF
whose page had such tags, handled later by an older copy of the toolkit
(another PC, an old backup of the scripts, an old jxl-photo-exe).
**How to tell:** in `cmd`, the masters that carry the box:
`exiftool -r -ext jxl -if "$Relation =~ /jxlphoto-tagbox:/" -p "$Directory/$FileName" "D:\Photos"`.
**What to do:** decode, export and recompress those masters only with
v2.31.1-dev23 or later, and never with `--delete-source` from an older copy.
A TIFF an older decoder already wrote from such a master lacks those tags:
decode the master again with a current version, if you still have it.

### A lossy JXL, JPEG or PNG made by the JPEG transcoder with its EXIF or XMP rewritten — before v2.31.1-dev22 (#972–#976)

**What:** the transcoder's lossy routes (a JPEG or PNG converted to JXL
with `--force-convert`, a JPEG or PNG exported from a JXL) had ExifTool
rewrite the EXIF and copy the XMP field by field. A maker note ExifTool
can parse was rebuilt without what it does not read (a Nikon's contrast
curve and its small preview image); an export's EXIF got the tags the EXIF
standard calls mandatory, lost a PNG's Interop tags and had some rationals
written again from their number; an XMP value came back in ExifTool's form
(`283/100` as `2.83`) and a namespace ExifTool cannot write was left out.
A lossy JXL of a JPEG kept the IPTC fields it copies into the XMP but not
the JPEG's IPTC record itself, and one whose profile cjxl described in its
own terms (sRGB, Display P3, a grey gamma) kept no copy of the profile's
bytes. The pixels and the lossless JPEG archives are not concerned.
**Which files:** the lossy JXLs, JPEGs and PNGs written by the transcoder
of every version up to v2.31.1-dev21, and of v2.31.1-rc1.
**How to tell:** in `cmd`, the files whose History has an entry by the
transcoder and one by those versions (a file whose source an older
transcoder already wrote is listed too):

```
exiftool -r -ext jxl -ext jpg -ext png -if "$HistoryParameters =~ /jxl_jpeg_transcoder:/ and $HistorySoftwareAgent =~ /jxl-photo (2\.(1\d|2\d|30)\.\S+|2\.31\.0\S*|2\.31\.1-(dev(\d|1\d|2[01])|rc1)) /" -p "$Directory/$FileName" "D:\Photos"
```

**What to do:** nothing is needed for the picture. While the JPEG or PNG a
lossy JXL was made from is still there, convert it again with
`--overwrite`; an export can be made again from its JXL the same way.

### A recompressed JXL's EXIF with values rewritten, tags added or moved — before v2.31.1-dev21 (#971)

**What:** the recompressor copied the source JXL's EXIF into the new file
tag by tag with ExifTool, which rewrote some values (a rational stored
with another denominator: `10/2500` as `1/250`, a camera's white point,
GPS), added the tags the EXIF standard calls mandatory when the source had
none, and left out or moved the private tags it does not know (65000 and
above in IFD0, which a master written before v2.31.1-dev19 or another
program's JXL may hold: one came back inside the ExifIFD under another
name). A file replaced in place kept only that copy. The pixels, the XMP
and the colours are not concerned.
**Which files:** the re-encodes, derivatives and in-place replacements
written by the recompressor of every version up to v2.31.1-dev20, and of
v2.31.1-rc1. A verbatim copy is not concerned.
**How to tell:** in `cmd`, the files whose History has an entry by the
recompressor and one by those versions (a file written by an older
encoder and recompressed by a newer version is listed too):

```
exiftool -r -ext jxl -if "$HistoryParameters =~ /jxl_recompressor:/ and $HistorySoftwareAgent =~ /jxl-photo (2\.(1\d|2\d|30)\.\S+|2\.31\.0\S*|2\.31\.1-(dev(\d|1\d|20)|rc1)) /" -p "$Directory/$FileName" "D:\Photos"
```

**What to do:** nothing is needed for the picture. While the source the
copy was made from is still there, recompress it again with `--overwrite`;
a file replaced in place keeps the values it has.

### A decoded TIFF's EXIF with values rewritten, tags added, or a later page's tags lost — before v2.31.1-dev20 (#961–#965)

**What:** the decoder wrote the TIFF's EXIF tag by tag with ExifTool and
tifffile, from the master's EXIF. ExifTool rewrote some values (a rational
stored with another denominator), added the tags the EXIF standard calls
mandatory when the master had none (`ExifVersion`,
`ComponentsConfiguration`, `FlashpixVersion`, `YCbCrPositioning`,
`ColorSpace`) and left out the ones it does not know; tifffile wrote a
resolution of 1/1 pixel without unit on a page that had none; a
`SampleFormat` of 4 (void) came back as unsigned. The pages after the
first of a multi-page TIFF got only a short list of IFD0 tags (no
`Software`, `ImageDescription`, `PageName` nor EXIF of their own), and
page 0 could take EXIF tags of another page. The decoder also removed a
`Software` or `ImageDescription` that the original TIFF itself held when
its value looked like tifffile's. The pixels, the XMP and the colours are
not concerned.
**Which files:** the TIFFs decoded from a JXL by every version up to
v2.31.1-dev19, and by v2.31.1-rc1 (the History's last entry by
`jxl_tiff_decoder`).
**How to tell:** in `cmd`, the TIFFs whose last History entry is a decode
by one of those versions (a TIFF saved by another program since then may
not be listed):

```
exiftool -r -ext tif -ext tiff -if "$HistoryParameters =~ /jxl_tiff_decoder: [^,]*\z/ and $HistorySoftwareAgent =~ /jxl-photo (2\.(1\d|2\d|30)\.\S+|2\.31\.0\S*|2\.31\.1-(dev(\d|1\d)|rc1)) [^,]*\z/" -p "$Directory/$FileName" "D:\Photos"
```

**What to do:** while the JXL is still there, decode it again with
`--overwrite` (a TIFF you edited since is refused, or replaced with a
warning: see the decoder's guide). The EXIF that comes back is what the
master holds: a master written before v2.31.1-dev19 carries the values its
own encode rewrote (the entry below).

### A master's EXIF with a few values rewritten, tags added or left out — before v2.31.1-dev19 (#955, #956)

**What:** the encoder copied a TIFF's EXIF into the master tag by tag with
ExifTool, which rewrites some values as it understands them (a camera's
`Make` with trailing spaces shortened, a white point or a rational stored
with another denominator, an `ExifVersion` it does not like replaced), adds
the tags the EXIF standard calls mandatory when the TIFF has none
(`ColorSpace`, `ExifVersion`, `YCbCrPositioning`, `ComponentsConfiguration`,
`FlashpixVersion`), and leaves out the ones it does not know (an unknown
ExifIFD tag, IFD0 tags such as `SampleFormat` or `PageName`, and some
private tags it turned into EXIF tags of another meaning). In a TIFF of
more than one page, a later page without an ExifIFD of its own got none,
or another page's. The picture, the XMP and the colours are not concerned;
no program the toolkit was tested with shows the difference, except for
the values themselves.
**Which files:** the masters encoded from a TIFF by every version up to
v2.31.1-dev18, and by v2.31.1-rc1 (the History's `converted` entry by
`jxl_tiff_encoder`). A recompressed copy or a TIFF decoded from such a
master carries the same EXIF. A master of a TIFF whose maker note ExifTool
could not parse was never written (the file was an error), so none exists.
**How to tell:** in `cmd`, the files with an entry of those versions (a
master encoded again later, from a TIFF decoded from one of them, keeps
that entry and is listed too):

```
exiftool -r -ext jxl -if "$HistorySoftwareAgent =~ /jxl-photo 2\.(1\d|2\d|30)\.|jxl-photo 2\.31\.0|jxl-photo 2\.31\.1-(dev([1-9]|1[0-8])|rc1)(?!\d)/" -p "$Directory/$FileName" "D:\Photos"
```

**What to do:** nothing is needed for the picture. To have the EXIF
exactly as the TIFF holds it, while the TIFF is still there, encode it
again with `--overwrite`; a TIFF already deleted cannot give it back.

### A JXL master changed on the disk was decoded, recompressed or used as proof without a word — before v2.31.1-dev16 (#946)

**What:** a lossless JXL has no checksum of its own, and djxl decodes most
changed bits with exit 0 (77 of 80 single bits flipped in a test master).
A master changed after it was written (a bad disk sector, a faulty copy)
was decoded to a TIFF or a PNG with other pixels, and with
`--delete-source` the master was then deleted; the recompressor in place
replaced it with a re-encode of the changed picture; an existing JXL output
proved its source archived. Since v2.31.1-dev16 every master the toolkit
encodes carries an integrity record (`jxlphoto-codesum`) and none of this
happens to a master that has one.
**Which files:** every JXL written before v2.31.1-dev16 has no record; it
is used as before, and a line at the end of each run counts such files.
Only a master whose bytes changed on the disk is concerned, and nothing in
the file tells it apart.
**How to tell:** the JXLs without a record (in `cmd`; a lossless JPEG
archive is listed too, and never carries one):

```
exiftool -r -ext jxl -if "not $XMP-dc:Relation or $XMP-dc:Relation !~ /jxlphoto-codesum:/" -p "$Directory/$FileName" "D:\Photos"
```

(tested: it lists a master whose record was removed and a JPEG archive, not
a master of v2.31.1-dev16).
**What to do:** nothing is needed. A backup that keeps its own checksums
(an MD5 or SHA list made when the master was written) is what finds a
changed old master; a decode or a recompression cannot.

### An 8-bit JPEG or PNG with a colour conversion made from an 8-bit decode — before v2.31.1-dev10 (#864)

**What:** a JPEG, or a PNG with `--bit-depth 8`, exported with `--to-srgb` or
`--icc-profile` and no resize or sharpening was converted from an 8-bit
decode in the master's own space. Rare colours (saturated, dark) of a wide
master (ProPhoto) came out a few levels off, up to 23 in the worst case
measured; a resized or sharpened copy was always made from 16 bits and is
not concerned. The masters are not concerned.
**Which files:** those exports, written since v2.31.0-rc5 (the version that
labels them; older ones carry no label and cannot be told from a plain
export).
**How to tell:** (in `cmd`)

```
exiftool -r -if "$XMP-dc:Relation =~ /jxlphoto-derived:(sRGB|AdobeRGB|icc-\w+)(\/q\d+)?(,|$)/ and ($FileType eq 'JPEG' or $BitDepth == 8) and $HistorySoftwareAgent =~ /jxl-photo 2\.(1\d|2\d|30)\.|jxl-photo 2\.31\.0|jxl-photo 2\.31\.1-dev[1-9] /" -p "$Directory/$FileName" "D:\Photos"
```

(tested: it lists such a JPEG of v2.31.1-dev9, not the one v2.31.1-dev10
makes with the same command).
**What to do:** nothing is needed for a picture to share. A sync does not
remake them; run the same command with `--overwrite` on the ones you want
exact.

### A JPEG's IPTC fields not in its lossy JXL; an upright export with its EXIF thumbnail lying; a grey derivative labelled sRGB — before v2.31.1-dev10 (#865, #866, #868, #875, #876)

**What:** (1) a JPEG converted lossy to JXL (`--force-convert`, a distance
above 0) whose caption, keywords or author lived only in its IPTC lost them
(a JXL has no IPTC box); with `--delete-source` the JPEG went too. (2) A PNG,
an upright JPEG (`--jpeg-orientation upright`) or a recompression of a JXL
made from a photo turned by its EXIF Orientation kept the EXIF thumbnail in
the stored order (shown lying) and the stored width and height. (3) A
derivative of an animated JXL held its first frame only. (4) A derivative of a
grey master asked for a colour conversion was labelled with the target
(`sRGB`) though grey is never converted, and its JPEG had no profile.
**Which files:** (1) lossy JXLs of the transcoder made from JPEGs with IPTC;
(2) such upright outputs; (3) derivatives of animations (other programs'
JXLs); (4) derivatives of grey scans since v2.31.0-rc5.
**How to tell:** (1) the lossy JXLs of JPEGs; look at whether the JPEG still
exists and has IPTC; (2) the outputs with a lying thumbnail; (4) the grey
derivatives labelled with a colour:

```
exiftool -r -ext jxl -if "$HistoryParameters =~ /jxl_jpeg_transcoder: from image\/jpeg to image\/jxl/ and $HistorySoftwareAgent =~ /jxl-photo 2\.(1\d|2\d|30)\.|jxl-photo 2\.31\.0|jxl-photo 2\.31\.1-dev[1-9] /" -p "$Directory/$FileName" "D:\Photos"
exiftool -r -if "$ThumbnailLength and $Orientation# == 1 and $ExifImageWidth > $ExifImageHeight and $ImageHeight > $ImageWidth" -p "$Directory/$FileName" "D:\Photos"
exiftool -r -if "$XMP-dc:Relation =~ /jxlphoto-derived:(sRGB|AdobeRGB|icc-)/ and ($ColorComponents == 1 or $ColorType =~ /Gr[ae]y/)" -p "$Directory/$FileName" "D:\Photos"
```

(each tested on files of v2.31.1-dev9: they list the lossy JXL of a rotated
JPEG, its PNG and a grey scan's sRGB JPEG, and none of what v2.31.1-dev10
writes from the same files). An animation is told by `jxlinfo` ("JPEG XL
animation") on the master.
**What to do:** (1) if the JPEG is still there, convert it again with
`--overwrite`; if it was deleted, its IPTC-only fields are gone. (2) remove the
thumbnail with `exiftool -IFD1:all= <file>`, or export again with
`--overwrite`. (3) export again: the derivative is refused now. (4) nothing
is needed (the pixels are right); a new export with `--overwrite` gets the
`grey` label and the grey profile.

### Lineage: a caption cut, a record not read, a transcoder JXL without one, `dc:Relation` values rewritten — before v2.31.1-dev10 (#867, #869, #870, #871)

**What:** (1) a caption that started like an encode record ("cjxl d=1 e=7 was
my export setting") was cut to "was my export setting" in the master and
every copy, and counted as a lossy generation; (2) a master made with
`--distance` below 0.0001 recorded `d=1e-05`, which no reader parsed; (3) a
lossy JXL of the transcoder carried no encode record, so a recompression saw
no generation; (4) `dc:Relation` values that looked like numbers or
booleans were rewritten in the master and in the TIFF decoded from it
("1.50" → "1.5", "1e3" → "1000.0", "true" → "True").
**Which files:** (1) masters of TIFFs with such a caption; (2) masters made
at such a distance; (3) lossy JXLs of the transcoder; (4) masters of TIFFs
with such values, and their decoded TIFFs.
**How to tell:** (1) the TIFFs with such a caption (their masters are the
ones cut); (2), (3) the files; (4) the masters with a value that is a number
with a decimal point, `True` or `False`:

```
exiftool -r -ext tif -if "$XMP-dc:Description =~ /(^|\|)\s*cjxl d=\S+ e=\d+ +[^|\s]/" -p "$Directory/$FileName" "D:\Photos"
exiftool -r -ext jxl -if "$HistoryParameters =~ /cjxl d=[0-9.]+e-/" -p "$Directory/$FileName" "D:\Photos"
exiftool -r -ext jxl -if "$HistoryParameters =~ /jxl_jpeg_transcoder: from image\/(jpeg|png) to image\/jxl(,|$)/" -p "$Directory/$FileName" "D:\Photos"
exiftool -r -ext jxl -if "$XMP-dc:Relation =~ /(^|, )(-?\d+\.\d+|True|False)(,|$)/ and $HistorySoftwareAgent =~ /jxl-photo 2\.(1\d|2\d|30)\.|jxl-photo 2\.31\.0|jxl-photo 2\.31\.1-dev[1-9] /" -p "$Directory/$FileName" "D:\Photos"
```

(each tested on files of v2.31.1-dev9; the last also lists a value that was
written that way on purpose — compare with the TIFF).
**What to do:** (1), (4) encode the TIFF again with `--overwrite` (the
caption and the values come back as they are); (2) nothing: since
v2.31.1-dev10 the old form is read; (3) nothing: the recompressor counts such
a file as one lossy generation of unknown distance.

### A Capture One export's TIFF back with one page less; `CreatorTool` "jxl_tiff_decoder" — before v2.31.1-dev9 (#863, #859)

**What:** the encoder leaves a Capture One export's small preview page out of
the JXL, and nothing recorded it: the TIFF decoded from such a master has one
page less than the original (the image, its profile and its metadata are all
there). And a master of v2.18 or older whose photo had no `CreatorTool`
decoded into a TIFF whose `CreatorTool` said `jxl_tiff_decoder`.
**Which files:** every master of a Capture One export written before
v2.31.1-dev9 (its preview is not in it, and no version can give the original
preview back: since v2.31.1-dev9 a new master records it and the decoder
rebuilds one of the same size from the image); decoded TIFFs of v2.18 masters.
**How to tell:** the masters of Capture One exports without the record (in
`cmd`):

```
exiftool -m -r -ext jxl -if "$Software =~ /Capture One/ and $XMP-dc:Relation !~ /jxlphoto-droppedpage/" -p "$Directory/$FileName" "D:\Photos"
```

and the decoded TIFFs with the decoder's name as `CreatorTool`:

```
exiftool -r -ext tif -if "$XMP-xmp:CreatorTool eq 'jxl_tiff_decoder'" -p "$Directory/$FileName" "D:\Photos"
```

(both tested: they list a master and a decode of v2.31.1-dev8, not those of
v2.31.1-dev9; the first also lists a Capture One export that was saved
without a preview page, from which nothing is missing — the master cannot
tell the two apart).
**What to do:** nothing is needed — the preview is rebuilt by any program that
needs one. If you still have the TIFFs and want the record, encode them again
with `--overwrite`. The `CreatorTool` can be removed with
`exiftool -XMP-xmp:CreatorTool= <file>`.

### IPTC fields lost from a block over 4 KB; numeric private TIFF tags not kept — before v2.31.1-dev9 (#861, #862)

**What:** a TIFF's IPTC block (tag 33723) over 4 KB — 300 Japanese keywords
make 7 KB — was not kept in the master: the fields copied into the XMP
(caption, keywords, creator, place...) survived, the others (Writer-Editor,
By-lineTitle, SupplementalCategories...) did not, and the log said the IPTC was
kept. The same for an IPTC block inside a Photoshop block over 4 KB. Private
TIFF tags of a numeric type that ExifTool does not copy by itself were not
kept at all (GeoTIFF's tags are not among them: ExifTool copies those, and
they always came back).
**Which files:** masters of TIFFs with such a block or such tags, rare in a
photo library (agencies' IPTC with many keywords; a program's own numeric
tags).
**How to tell:** from the TIFF, while you still have it (in `cmd`) — an IPTC
block over 4 KB:

```
exiftool -r -ext tif -if "${IPTC-NAA} =~ /Binary data (\d{5,}|[5-9]\d{3}|4[1-9]\d\d|409[7-9]) bytes/" -p "$Directory/$FileName" "D:\Photos"
```

(tested on such a TIFF; it does not list a decode of the master, which lost
the block). A numeric private tag has no test of its own: ExifTool shows a
tag it does not know only with `-u`, by number.
**What to do:** if you still have the TIFFs, encode them again with
`--overwrite`. Without the TIFF, the fields that reached the XMP are all that
is left.

### Masters of a multi-page TIFF with another page's EXIF or XMP — before v2.31.1-dev9 (#851–#854, #857)

**What:** in a TIFF of more than one page, each page's JXL got page 0's XMP
packet even when the page had its own, the ExifIFD of the LAST page when
several pages had one (a stack of camera frames), and IFD0 tags only another
page had (page 0's `Make` on its thumbnail page's JXL). In a folder with `%`
in its name, Adobe Camera Raw's IFD0 `OwnerName` (tag 65000) replaced the
camera's ExifIFD `OwnerName`. `InteropIndex`, `InteropVersion` and
`CompressedBitsPerPixel` never reached a master. A grey TIFF with two extra
channels was archived as an RGB image with nothing saying so.
**Which files:** masters of multi-page TIFFs; rare in practice — the usual
multi-page TIFFs (scans, Capture One exports) have EXIF and XMP on page 0
only, and the decoded TIFF takes page 0's. The `%`/ACR case takes a TIFF
saved by Camera Raw in a folder with `%`.
**How to tell:** the JXLs of a page after the first (in `cmd`):

```
exiftool -r -ext jxl -if "$XMP-dc:Relation =~ /jxlphoto-page:[1-9]/" -p "$Directory/$FileName" "D:\Photos"
```

and the masters that carry Camera Raw's tags:

```
exiftool -r -ext jxl -if "$XMP-dc:Relation =~ /jxlphoto-tifftag:650\d\d:/" -p "$Directory/$FileName" "D:\Photos"
```

(both tested: they list the page-1 and page-2 JXLs of a 3-page TIFF, and the
master of a TIFF with tag 65000, and nothing else). The missing Interop tags and
the grey-with-extras layout cannot be told from the master.
**What to do:** if you still have the TIFFs, encode them again with
`--overwrite`. Without the TIFF nothing is lost in the pixels; only those
metadata fields are as described.

### Decoded TIFFs without their later pages' tags; `--matrix` a stop darker — before v2.31.1-dev9 (#849, #850, #855)

**What:** the decoder wrote every page after the first with a resolution of
1 × 1 "no unit" and without its own `Orientation`, `PageNumber`, `WhitePoint`,
`PrimaryChromaticities` and `X/YPosition`; a TIFF whose resolution had no
`ResolutionUnit` (some Epson scans) came back "per nothing" (2400 dpi shown as
72 by some programs). `--matrix` on a lossless master attached the original
profile to pixels djxl had not converted: the TIFF came out about a stop
darker, with an OK.
**Which files:** multi-page TIFFs the decoder wrote (scans with a preview or an
IR page, camera TIFFs with a thumbnail page), TIFFs of scans without a
resolution unit, and every `--matrix` decode of a lossless master.
**How to tell:** decoded TIFFs whose second page has "no unit" (in `cmd`):

```
exiftool -r -ext tif -if "$HistorySoftwareAgent =~ /jxl-photo/ and $IFD1:ResolutionUnit eq 'None' and $IFD1:Compression !~ /JPEG/" -p "$Directory/$FileName" "D:\Photos"
```

and decoded TIFFs whose resolution lost its unit:

```
exiftool -r -ext tif -if "$HistorySoftwareAgent =~ /jxl-photo/ and $IFD0:ResolutionUnit eq 'None' and $IFD0:XResolution != 1" -p "$Directory/$FileName" "D:\Photos"
```

(both tested: they list a decode of v2.31.1-dev8 and not the decode of the
same JXLs by v2.31.1-dev9; the `JPEG` test leaves out the decoder's own
preview page). A `--matrix` decode cannot be told from its file (it carries
`jxlphoto-reduced:matrix` since v2.31.1-dev7).
**What to do:** decode the JXLs again with `--overwrite` (the JXL is the
master: nothing is lost). A `--matrix` decode of a lossless master is refused
since v2.31.1-dev9.

### A master deleted behind a reduced decode to TIFF — before v2.31.1-dev7 (#801)

**What:** a TIFF decoded at `--depth 8` from a 16-bit master, through
`--matrix` (with or without `--target-icc`), with `--basic` attaching
another profile than the master's, or from a lossy master whose scanner
profile can only be approximated, is not a copy of the master. The run that
wrote it kept the JXL, but a LATER run with `--delete-source
--delete-skipped` over the same folders took that TIFF for the archive and
deleted the JXL. What is left is the reduced TIFF.
**Which files:** decoded TIFFs of any version before v2.31.1-dev7, when such
a decode was followed by a `--delete-skipped` run; rare — it took a reduced
decode and then a deleting run over its output.
**How to tell:** the 8-bit TIFFs the decoder wrote (in `cmd`):

```
exiftool -r -ext tif -if "$HistorySoftwareAgent =~ /jxl-photo/ and $BitsPerSample =~ /^8/" -p "$Directory/$FileName" "D:\Photos"
```

(tested: it lists a decode written with `--depth 8`, not the 16-bit decode
of the same master beside it). A TIFF decoded with
`--matrix` or `--basic` cannot be told from its file; you know those from
your own runs. For each one, check whether its JXL is still there.
**What to do:** if the JXL is gone, that TIFF is what remains: restore the
master from a backup if you have one. Since v2.31.1-dev7 such a TIFF carries
`jxlphoto-reduced` and a later `--delete-skipped` keeps the JXL — also behind
TIFFs written before (recognised by their depth or profile).

### A JPEG archive stamped by the encoder's `--provenance adopt` — before v2.31.1-dev7 (#799)

**What:** `--provenance adopt` (with or without `--no-adopt-scan`), in a
mode that merges folders, with `--delete-source --delete-skipped`, took a
lossless JPEG archive (a JXL the transcoder made from a JPEG) lying at a
TIFF's output name for that TIFF's master: it wrote its record into the
archive — for a JPEG that carried XMP of its own, `djxl` then no longer
rebuilds it bit for bit — and deleted the TIFF behind it.
**Which files:** lossless JPEG archives at the output name of a TIFF in such
a run; rare — it took a JPEG archive named like the TIFF's output, in the
TIFF's output folder, and the adopt flag.
**How to tell:** such an archive carries the encoder's `jxlphoto-src` and no
history entry written by jxl-photo (the adopt stamp writes none; the JPEG's
own history, a Lightroom export's say, may be there) (in `cmd`):

```
exiftool -r -ext jxl -if "$Relation =~ /jxlphoto-src/ and (not $HistorySoftwareAgent or $HistorySoftwareAgent !~ /jxl-photo/)" -p "$Directory/$FileName" "D:\Photos"
```

then `jxlinfo <file>` on each one listed: an archive says `JPEG bitstream
reconstruction data available` (a master written before v2.13.0, which had no
history yet, or adopted from before v2.0.0 is listed too, and says no such
thing). Tested on three archives stamped that way — from a JPEG without XMP,
from one with XMP of its own and from one with another program's history —
all listed; a normal master and a lossy JPEG → JXL beside them are not.
**What to do:** if you still have the TIFF or the JPEG, keep it. The audit
`py jxl_jpeg_transcoder.py "D:\Photos" --repair-jbrd --dry-run` says whether
such an archive still rebuilds its JPEG (`OK`: it does — the one tested
above made from a JPEG without XMP still did) or can be repaired (`WOULD
REPAIR`: the two made from a JPEG with XMP); the archive's picture itself is
whole (`djxl` decodes it), only the JPEG's exact bytes are at stake.

### A JPEG archive repaired by `--repair-jbrd` but left with its old checksum line — before v2.31.1-dev6 (#795)

**What:** `--repair-jbrd` (archives of v2.0.0–v2.0.3) replaced the file
first and wrote its `checksums.md5` lines after. When `checksums.md5` was
held by another program at that moment, the repaired file stayed under the
line of the ORIGINAL JPEG: every later audit says `REBUILDS ANOTHER JPEG`,
the lossless recovery says `MD5 FAIL (output deleted)`, and no run fixed it.
The repair itself had said "checksums.md5 could NOT be updated". The archive
is fine: it rebuilds a JPEG with the same image data (its metadata bytes
differ, as after any such repair).
**Which files:** lossless JPEG archives repaired that way by any version
before v2.31.1-dev6; rare — it took the database locked during the repair.
**How to tell:** a JPEG archive carries no history (see above), so the
ExifTool command cannot find it. The audit does (it changes nothing):

```
py jxl_jpeg_transcoder.py "D:\Photos" --repair-jbrd --dry-run
```

and lists such a file as `REBUILDS ANOTHER JPEG`. (With djxl 0.11 or 0.12 an
archive cjxl 0.13 made gives the same line — the entry "JPEG archives
rebuilt only by djxl 0.13" below; check with djxl 0.13 first.)
**What to do:** if you still have the original JPEG, keep it and archive it
again. If not, and the file was one `--repair-jbrd` repaired, give the
database the JPEG it rebuilds (in `cmd`):

```
djxl --reconstruct_jpeg "D:\Photos\DSC_0001.jxl" "%TEMP%\rebuilt.jpg"
certutil -hashfile "%TEMP%\rebuilt.jpg" MD5
```

then add a line `<that MD5>  DSC_0001.jxl` (two spaces) at the end of the
folder's `checksums.md5` in Notepad, and delete `rebuilt.jpg`. The audit
then says OK (tested on a real archive).

### A master without the TIFF's XMP when its packet was damaged — before v2.31.1-dev5 (#782, #784)

**What:** a TIFF whose XMP packet ExifTool cannot parse (cut short by a
crash or another program, one damaged byte) gave a master reported OK
without any of that XMP — title, keywords, rating, a scanner's own
namespace — and `--delete-source` deleted the TIFF. More rarely, a read of
the TIFF's XMP fields that failed for an instant (an ExifTool stopped mid
read) left out the user's own `dc:Relation` values the same way. The
pixels, the EXIF and the colour profile were kept.
**Which files:** masters made that way by any version before v2.31.1-dev5.
**How to tell:** while the TIFF is still there, ExifTool names its damaged
packet (in `cmd`):

```
exiftool -r -ext tif -ext tiff -if "$Warning =~ /XMP format error|Invalid XMP/i" -p "$Directory/$FileName" "D:\Photos"
```

A failed read left no trace and cannot be found.
**What to do:** repair the TIFF's XMP in the program that wrote it (or
accept it as lost), then encode it again with `--overwrite`. When the TIFF
was deleted, its XMP was already damaged there: the master holds everything
else.

### A master whose codestream says sRGB after a failed ICC test — before v2.31.1-dev5 (#783)

**What:** with the cautious ICC strategy (the default), the first file of
each colour profile is tested with a small cjxl/djxl round trip. When cjxl
could not even write its test file (a full temp disk, an antivirus holding
it), that was taken for "cjxl refuses this profile" and "skip" was cached
for good: every later lossy master of that profile was written with sRGB in
its codestream and the real profile in XMP only. The toolkit's decoder
takes the XMP profile, so a TIFF decoded from such a master is right; other
viewers show the master's colours wrong (dull, like an untagged wide-gamut
file).
**Which files:** lossy masters of a wide-gamut profile (ProPhoto, Adobe RGB,
Display P3...) written after such a test by any version before
v2.31.1-dev5; v2.31.1-dev5 tests every profile once more (cache generation
`t=4`).
**How to tell:** jxlinfo shows sRGB primaries for a master whose TIFF is not
sRGB (in `cmd`; masters of sRGB TIFFs, and of a table-curve profile that
can never go into a lossy codestream, are listed too and are fine):

```
for /r "D:\Photos" %f in (*.jxl) do @jxlinfo "%f" | findstr /c:"Primaries: sRGB" >nul && echo %f
```

**What to do:** if the TIFF still exists, encode it again with
`--overwrite`: the profile is tested again and goes into the codestream
when it can. Without the TIFF, decode the master to a TIFF with the
toolkit's decoder (the colours are right there).

### A JPEG archive taken for an ordinary JXL for an instant; a truncated copy counted done — before v2.31.1-dev4 (#770, #772, #773, #778)

**What:** a lossless JPEG archive (jbrd) whose box could not be read at the
moment it was checked — another program (an antivirus, a sync client)
holding the file for an instant — was taken for an ordinary JXL:
- the recompressor re-encoded it lossy (with `--on-unknown convert`), in
  place or into its output folder: the JPEG can no longer be rebuilt from
  that file (#770);
- the transcoder's `--force-convert` at distance 0 on a JPEG wrote its
  metadata INSIDE the fresh archive and said OK: djxl no longer rebuilds the
  JPEG byte for byte from it (#772; the JPEG itself was kept, the delete gate
  rebuilds before it deletes);
- auto mode decoded the archive by its pixels into `recovered_jpeg`: that
  JPEG is not the original (#773; the archive was kept).
Separately, a recompressor keep-smaller copy that failed half-way (a full
disk, Python 3.9–3.11) stayed as a truncated output, counted as done (#778).
All need a precise unlucky moment.
**Which files:** files written that way by any version before v2.31.1-dev4.
**How to tell** (in `cmd`):
- re-encoded archives — a JXL whose first master was a JPEG and that the
  recompressor wrote; the list also holds the archives you converted on
  purpose (`--jbrd-policy convert`) and recompressed copies of the
  transcoder's lossy JXLs:

  ```
  exiftool -r -ext jxl -if "$XMP-dc:Relation =~ /jxlphoto-origin:jpeg/ and $HistoryParameters =~ /jxl_recompressor:/" -p "$Directory/$FileName" "D:\Photos"
  ```
- archives with metadata written inside — the transcoder's audit names them
  `STILL BROKEN` (nothing is written with `--dry-run`):
  `python jxl_jpeg_transcoder.py "D:\Photos" --repair-jbrd --dry-run`
- a pixel decode in the recovery's place — a bit-exact recovery carries no
  marks, a pixel decode does:

  ```
  exiftool -r -ext jpg -if "$XMP-dc:Relation =~ /jxlphoto-src/ and $Directory =~ /recovered_jpeg/" -p "$Directory/$FileName" "D:\Photos"
  ```
- truncated copies: `exiftool -r -ext jxl -validate -if "$Validate ne 'OK'" -p "$Directory/$FileName" "D:\Photos"`

**What to do:** if the original JPEG still exists, transcode it again
(`--force-transcode`, with `--overwrite` over the damaged archive); a
re-encoded JXL still holds the picture, only not the JPEG's bytes. Delete a
pixel-decoded JPEG in `recovered_jpeg` and run the recovery again: its
archive is intact. Delete a truncated copy and run the recompressor again.

### A Motion Photo's video deleted with its JPEG — before v2.31.0-rc8 (#748)

**What:** a lossy JPEG → JXL (`--force-convert`, the wizard's "Re-encode
JPEGs lossy") encodes the JPEG's first image only. With `--delete-source`, a
Motion Photo (a phone's photo with a short video after it) was deleted, and
its video with it; the JXL holds the photo. The lossless archive
(`--force-transcode`) holds the whole file and was never concerned.
**Which files:** JXLs made that way from Motion Photos by any version before
v2.31.0-rc8, with `--delete-source`.
**How to tell:** their XMP still announces the video (in `cmd`):

```
exiftool -r -ext jxl -if "$XMP-GCamera:MotionPhoto or $XMP-GCamera:MicroVideo" -p "$Directory/$FileName" "D:\Photos"
```

**What to do:** the video is not in the JXL; if you keep the phone's
originals elsewhere (a backup, the cloud), those still have it. The JXL is a
good photo as it is.

### A decoded TIFF without its colour profile, its JXL deleted — before v2.31.0-rc8 (#746)

**What:** a master whose encode kept its real profile in XMP only (the
`skip`/cautious ICC strategies) was decoded to a TIFF with NO profile when
the decoder's read of that XMP failed (ExifTool killed or timed out), the run
said OK, and `--delete-source` deleted the JXL. It took a failing ExifTool.
**Which files:** TIFFs restored with `--delete-source` by any version before
v2.31.0-rc8.
**How to tell:** this lists the restored TIFFs without a profile (in `cmd`);
those whose original had one (every Capture One export does) are the ones
concerned:

```
exiftool -r -ext tif -ext tiff -if "$XMP-dc:Relation =~ /jxlphoto-src/ and not $ICC_Profile:ProfileDescription" -p "$Directory/$FileName" "D:\Photos"
```

**What to do:** decode the JXL again from a backup if you have one. If you
know which profile the export had, you can assign it:
`exiftool -overwrite_original "-ICC_Profile<=ProPhoto.icm" "file.tif"`.

### A multi-page document left half replaced or half deleted — before v2.31.0-rc8 (#751, #752, #762)

**What:** three ways to split a multi-page document (a scan with its
infrared page, a split TIFF):
- an in-place recompression (mode 8, or mode 0 without an output folder)
  whose page was held open by another program replaced the other pages and
  kept that one: one document in two generations, and every later run held
  it so ("GROUP HELD IN PLACE") (#752);
- a Ctrl+C during the recompressor's deletes deleted some pages of a group
  and kept the others: later runs keep those "for good" ("only 2 of the 3
  pages ... are in this run") (#751);
- two quick Ctrl+C during the decoder's deletes deleted page 0's JXL and left
  the others, the TIFF complete: later deleting runs refuse the group ("the
  marker of a DIFFERENT JXL") (#762).
**How to tell:** those lines in a later run's log; for #752, the run's own
log has `REPLACE FAILED` for one page and `REPLACED` for its siblings.
**What to do:** every page is a valid JXL and nothing is lost. For #751 and
#762, the recompressed copy or the TIFF is complete: check it, then delete
the leftover pages by hand. For #752, the document decodes as it is; to have
it in one generation, encode it again from its TIFF (or decode it and encode
the TIFF again).

### An output without `jxlphoto-origin` — before v2.31.0-rc8 (#753)

**What:** when ExifTool could not read an input's marks, its output got no
`jxlphoto-origin` (where the first master came from), and a deleting run
deleted the input anyway — the only file that mark can come from.
**Which files:** masters, lossy JPEG → JXL files and recompressed JXLs written
by v2.10.0 to v2.31.0-rc7 while ExifTool failed.
**What to do:** nothing is needed: a missing origin reads as "unknown", the
safe side (photo-backup and the recompressor's regeneration guard treat it
so). A master made again from its TIFF with `--overwrite` gets it.

### Originals deleted that the new file did not hold whole — before v2.31.0-rc8 (#747, #749, #750)

**What:** three rare cases, each needing an unusual setup: a 16-bit PNG
export retouched in place and then a deleting export run with
`--delete-skipped` deleted its master (#747); a copy out of a staging folder
on another drive that changed bytes without an error (failing hardware) was
not compared before its source was deleted (#749); another program's JXL
with more channels than one alpha (a depth map) was decoded to a TIFF or a
16-bit PNG and deleted (#750).
**How to tell / what to do:** the deleted file cannot be found from what is
left; restore it from a backup if you think you are concerned.

### An RGB+IR scan without an `ExtraSamples` tag, its infrared taken for transparency — before v2.31.0-rc7 (#729)

**What:** a TIFF with a fourth sample and no `ExtraSamples` tag — VueScan's
RGBI scans (RGB + infrared) have none — got no `jxlphoto-extrasamples`
marker, and every later step took the infrared for transparency: the master's
Explorer thumbnail is nearly white; a copy the recompressor or the transcoder
made of it (sRGB, resized) is see-through where the film blocks the infrared
(on a black-and-white silver film: the whole picture); a TIFF the decoder
restored declares the infrared as alpha (`ExtraSamples` 2), and an encode of
that TIFF records real alpha (`jxlphoto-extrasamples:2`). The master's
samples are intact: a lossless scan comes back bit for bit.
**Which files:** masters of such scans, the copies made from them and the
TIFFs restored from them, by any version before v2.31.0-rc7.
**How to tell:** this lists the masters (in `cmd`; in PowerShell put the
condition and the `-p` in single quotes). Another scanner that writes RGB +
infrared without the tag would be the same: its name is in the Software tag.

```
exiftool -m -r -ext jxl -if "$Software =~ /VueScan/i and $XMP-dc:Relation !~ /jxlphoto-extrasamples/" -p "$Directory/$FileName" "D:\Photos"
```

**What to do** (tried on a real master of v2.31.0-rc6, in a folder named
with Japanese characters, `[ ]` and `%`):
1. Add the marker to those masters, with the same condition:
   ```
   exiftool -m -r -ext jxl -overwrite_original -if "$Software =~ /VueScan/i and $XMP-dc:Relation !~ /jxlphoto-extrasamples/" "-XMP-dc:Relation+=jxlphoto-extrasamples:0" "D:\Photos"
   ```
   Without `-P`: the masters get today's date, so the copy runs below make
   their copies again. A master with three channels that gets the marker by
   mistake is not affected: it only speaks of a fourth channel.
2. Make their Explorer thumbnails again (v2.31.0-rc7 or later), on the
   folders that hold them: `--refresh-explorer-thumbnails --explorer-thumbnail
   off`, then the same with `--explorer-thumbnail on` (menu 6 in the wizard).
   The refresh rewrites only a missing thumbnail, hence the two steps; it
   redoes the thumbnails of every JXL in those folders, and keeps their dates.
3. Make the copies again with your usual runs (`--sync` sees the newer
   masters; a transcoder copy needs `--overwrite`), and decode again any TIFF
   restored from such a master.
4. A TIFF restored from such a master and encoded again carries
   `jxlphoto-extrasamples:2`: swap it for `0` in the same way
   (`"-XMP-dc:Relation-=jxlphoto-extrasamples:2" "-XMP-dc:Relation+=jxlphoto-extrasamples:0"`).

### A lossy grey master whose grey profile was never tested — before v2.31.0-rc7 (#731)

**What:** the encoder's cautious ICC test ran every profile on a colour test
image; cjxl refuses a grey profile on one, and the verdict was "skip": the
lossy master of a grey TIFF with a grey profile (EPSON Gray - Gamma 1.8,
Photoshop's Dot Gain) keeps that profile in XMP only, and its image says sRGB
grey. A viewer that reads only the image shows it with the sRGB curve — for
gamma 1.8, mid-greys clearly darker. The toolkit's own decode, its copies and
its thumbnails use the real profile and are right; the pixels are not
changed.
**Which files:** LOSSY masters of grey TIFFs with a grey profile — grey
exports archived at a distance above 0, grey scans with `--scan-distance`
above 0. Scans archived lossless (the default) are not concerned.
**How to tell:** the encoder's log of that run says `Cautious ICC: skip for
<name>`, and `jxlinfo -v` on the master says `Grayscale`, `lossy` and
`Transfer function: sRGB` while the TIFF's profile is not an sRGB grey.
**What to do:** encode those TIFFs again with `--overwrite` (v2.31.0-rc7 or
later); the first run tests each profile once more (the cache's verdicts of
older versions are not used).

### A copy of a scan's infrared page in the delivery folders — before v2.31.0-rc7 (#730)

**What:** SilverFast writes the infrared of a scan as a page of its own. The
recompressor's copies (sRGB, smaller, resized) and the transcoder's resized
or colour-converted JPEG/PNG made a copy of that page too: a grey "photo" of
the infrared next to each scan's copy. The masters are right (the infrared
page is part of the archive).
**Which files:** `<name>_page2.jxl` (the infrared page's number) in the copy
folders of split SilverFast scans, and the transcoder's `<name>_page2.jpg`.
**How to tell:**

```
exiftool -r -ext jxl -if "$XMP-dc:Relation =~ /jxlphoto-subfiletype:4\b/ and $XMP-dc:Relation =~ /jxlphoto-derived/" -p "$Directory/$FileName" "D:\Photos"
```

**What to do:** delete those copies; v2.31.0-rc7 no longer makes them.

### A burst frame stamped as another photo's archive by `--provenance adopt` — before v2.31.0-rc7 (#732)

**What:** `--provenance adopt` proves that an archive without provenance
marks (written before v2.0.0) is this TIFF's by decoding it and comparing;
the floor was 20 dB, which only catches a broken encode. In a folder-merging
mode (2/4/5/6/7), a different photo of the same name — a frame of the same
burst — passed: the archive was stamped with that TIFF's marks and the TIFF
deleted (`--delete-skipped`), or, when that TIFF was newer, the archive was
overwritten by it, and the other photo's only archive was gone.
**Which files:** only with `--provenance adopt`, old markerless archives,
`--delete-source` and two photos of one name in one output folder.
**How to tell:** the run's log says `Provenance: adopting N existing
output(s)`; compare those masters' capture time with their TIFF's.
**What to do:** a backup is the only way back for a replaced archive.
v2.31.0-rc7 adopts only a pixel-identical lossless archive or a lossy one of
35 dB and more, and never one whose capture time differs.

### A lineless JPEG archive deleted after a recovery with djxl 0.11/0.12 — before v2.31.0-rc7 (#733)

**What:** the JXL → JPEG recovery with `--delete-source` deleted the archive
when djxl's rebuild exited 0. djxl 0.12 and 0.11 rebuild another JPEG — the
same picture, at most 1–2 levels apart in some pixels — from an archive cjxl
0.13 wrote with its defaults; without the archive's `checksums.md5` line
nothing compared it, so the original JPEG's bytes went with the archive.
**Which files:** archives without their line (another program's, a `.jxl`
copied alone) written by cjxl 0.13 with its defaults (see #669 below),
recovered with djxl 0.11 or 0.12 and `--delete-source`.
**How to tell:** that run's log has `OK (no MD5 stored)` and then `DELETED
source` for the file.
**What to do:** the JPEG left is a faithful picture; the original bytes come
back only from a backup. v2.31.0-rc7 deletes an archive only when the
recovered JPEG matched its line in the same run.

### A JPEG archive deleted by a decode to TIFF — before v2.31.0-rc7 (#745)

**What:** the TIFF decoder with `--delete-source` treated a lossless JPEG
archive (a JXL made from a JPEG, with its JPEG inside) like any master: it
wrote a TIFF of its pixels and deleted the JXL. The picture is in the TIFF;
the original JPEG's bytes — and an MPO preview or an HDR gain map after its
image — went with the archive.
**Which files:** JPEG archives in a folder decoded to TIFF with
`--delete-source` (the wizard's decode task with [D]), in modes 0–5 and 8 —
modes 6/7 leave the transcoder's `JXL_jpeg` folders out.
**How to tell:** that run's log has `DELETED source | <name>.jxl` for a JXL
that was a JPEG archive; its line is usually still in the folder's
`checksums.md5` (`<md5>  <name>.jxl`), naming a JXL that is no longer there.
**What to do:** the original JPEG comes back only from a backup; the TIFF is
a faithful picture. v2.31.0-rc7 keeps such a JXL (only the transcoder's
bit-exact recovery deletes it).

### A master replaced by a 16-bit PNG without its TIFF's tags — before v2.31.0-rc7 (#734)

**What:** a 16-bit PNG export with `--delete-source` (the wizard's Export
PNGs with [D]) replaced masters that carried their TIFF's own tags — the IPTC
block (Capture One exports have one), Photoshop resources, a scanner's
private tags (`jxlphoto-tifftag`) — which a PNG cannot hold. Once the TIFF
was gone too, so were those tags. The pixels and the rest of the metadata are
in the PNG.
**How to tell:** a folder where 16-bit PNGs took the place of the JXLs.
**What to do:** encoding the PNG again gives back the picture, not those
tags; most of the IPTC fields are in the PNG's XMP. v2.31.0-rc7 keeps such a
master.

### JPEG exports archived and removed from their folder — before v2.31.0-rc7 (#736)

**What:** a mode-6 JPEG → JXL run (and mode 7 without a subfolder) took the
toolkit's own JPEG exports below the export marker (resized or sRGB copies of
masters, e.g. in `_EXPORT\JPG_web`) for photos: it archived each next to the
real archives, and with `--delete-source` deleted it from the export folder.
Nothing is lost: the archive gives that export back bit for bit, and the
master can make it again.
**How to tell:**

```
exiftool -r -ext jxl -if "$Directory =~ /JXL_jpeg/i and $XMP-dc:Relation =~ /jxlphoto-derived/" -p "$Directory/$FileName" "D:\Photos"
```

lists the archives of exports (a lossless archive keeps the JPEG's own XMP;
`JXL_jpeg` is the folder those archives go to, `EXPORT_JXL_FOLDER` — put
yours if you changed it).
**What to do:** make the exports again from the masters (or recover them with
`--force-transcode --decode`), and delete those archives.

### "Convert to sRGB" left the JPEG archives in their own profile — before v2.31.0-rc7 (#735)

**What:** the transcoder's auto mode with `--to-srgb` or `--icc-profile` (the
wizard's Export JPEGs with Convert to sRGB) recovered each lossless JPEG
archive bit for bit, in its own profile (ProPhoto, Display P3), while it
converted the other masters. Those JPEGs are the originals, not sRGB copies.
**How to tell:** in such an export folder, a JPEG without a
`jxlphoto-derived` mark is one of those.
**What to do:** delete those JPEGs and run the export again (v2.31.0-rc7 or
later): it refuses to overwrite a file that is not one of its copies.

### A later page of a multi-page TIFF with the wrong orientation — v2.31.0-rc5 only (#713)

**What:** the master of page 1 (and after) of a multi-page TIFF came out with
a wrong EXIF Orientation — 3 ("Rotate 180") where the page said 1 or 8, page
0's value where it said anything else — and with page 0's ResolutionUnit. A
viewer can show that page's JXL turned, and so are the JPEG the transcoder
makes of it and the TIFF of that page alone (`--no-reconstruct-multipage`).
The whole TIFF the decoder rebuilds is right: it takes its tags from page 0.
The pixels are untouched.
**Which files:** the JXLs of pages 1 and after (`<name>_page1.jxl`, …) that
v2.31.0-rc5 wrote — mostly camera TIFFs with a thumbnail page (Fuji, NX
Studio). Page 0's master is right.
**How to tell:** this lists every master of a page 1 or after that rc5 wrote
(in `cmd`; in PowerShell put the condition and the `-p` in single quotes):

```
exiftool -r -ext jxl -if "$XMP-xmpMM:HistorySoftwareAgent =~ /jxl-photo 2\.31\.0-rc5/ and $XMP-dc:Relation =~ /jxlphoto-page:[1-9]/" -p "$Directory/$FileName" "D:\Photos"
```

**What to do:** encode the TIFFs of those masters again with `--overwrite`
(v2.31.0-rc6 or later): the TIFF has the right values. These pages are
usually small (a camera's thumbnail page), so it is quick.

### The Explorer thumbnail of a lossy scan whose profile is in XMP only — before v2.31.0-rc6 (#722)

**What:** a lossy master whose colour profile went to XMP only (the encoder's
"skip" for a profile cjxl cannot carry, typically a scanner's) got an Explorer
thumbnail in the wrong colours wherever the thumbnail was made from the file:
the recompressor, `--refresh-explorer-thumbnails`, the encoder's fallback.
Only the thumbnail; the image and its profile are right.
**Which files:** lossy JXLs of scans with a scanner profile that have an
Explorer thumbnail (since v2.16.0).
**What to do:** make their thumbnails again (v2.31.0-rc6 or later): run
`--refresh-explorer-thumbnails --explorer-thumbnail off` on their folder (the
thumbnails are removed), then again with `--explorer-thumbnail on`. The
refresh rewrites a thumbnail only when it is missing or names other pixels,
hence the two steps.

### A transcoder copy of an RGB+IR scan coloured by its IR — before v2.31.0-rc6 (#714)

**What:** a resized, sharpened or colour-converted JPEG/PNG the transcoder
made from a 4-sample scan (RGB + infrared, ExtraSamples 0) had its colours
weighted by the IR (red where it should be purple), and a PNG copy carried
the IR as its transparency.
**Which files:** such copies of RGB+IR scans (VueScan's RGBI); a scanner that
writes the IR as a page of its own (SilverFast) is not concerned.
**What to do:** make them again with `--overwrite`.

### A master that failed its check before a delete kept its name — before v2.31.0-rc5 (#701)

**What:** with `--delete-source`, a JXL that failed its round-trip check in
the delete gate kept its TIFF (right) but also its final name, and every
`--sync` after it took it for up to date. Rare: a check fails only on a
broken encode.
**Which files:** masters made from TIFFs in deleting runs.
**How to tell:** the run's log has `KEEP source (round-trip verification
FAILED`; the TIFF is still beside its JXL.
**What to do:** encode those TIFFs again with `--overwrite`.

### The Explorer thumbnail of an RGB+IR scan — before v2.31.0-rc5 (#700)

**What:** the thumbnail of a 4-sample film scan (RGB + infrared) was
flattened on white through the IR channel, taken as alpha: paler colours.
Only the thumbnail; the image is right.
**Which files:** JXLs of RGB+IR scans with an Explorer thumbnail.
**What to do:** run `--refresh-explorer-thumbnails --explorer-thumbnail off`
on their folder (encoder or recompressor: the thumbnails are removed), then
again with `--explorer-thumbnail on`. The refresh rewrites a thumbnail only
when it is missing or names other pixels, hence the two steps.

### A TIFF re-exported during its encode — before v2.31.0-rc5 (#699)

**What:** a TIFF rewritten while its page was being encoded, in a run that
did not delete: the master held the old version with a newer date, so every
`--sync` after it said "up to date". Rare: it takes an export landing during
that very file's encode.
**Which files:** masters made from TIFFs.
**How to tell:** a master whose `jxlphoto-srcsum` is not its TIFF's (a sync
with `--provenance content`, or the decoder's restore compared with the TIFF).
**What to do:** encode the TIFF again with `--overwrite`.

### Private TIFF tags from 65000 up — TIFFs decoded before v2.31.0-rc5 (#698)

**What:** the decoder wrote a TIFF's private tags back from the master's
`jxlphoto-tifftag` tokens, but those from 65000 up (65000 is Adobe Camera
Raw's OwnerName for ExifTool) were moved or removed by the EXIF copy after
them. The master keeps them.
**Which files:** TIFFs restored from masters of TIFFs that had such tags.
**What to do:** decode them again from their masters if you need those tags.

### A caption with `|` — before v2.31.0-rc5 (#697)

**What:** the clean-up of the encode record rewrote a caption or comment
with a `|` in it although it held no record: `Tokyo|Kyoto` became
`Tokyo | Kyoto`, `A || B` became `A | B`.
**Which files:** masters and copies whose dc:Description or UserComment had
a `|`.
**What to do:** correct the caption by hand, or encode again from the TIFF.

### Page 0 of a multi-page TIFF took page 1's EXIF values — before v2.31.0-rc5 (#696)

**What:** for the EXIF tags several pages carry, page 0's master took the
last page's value: `PageNumber 1 2`, an `Artist` given only to page 1, a
SilverFast scan's `CompressedBitsPerPixel`; the TIFF decoded from it the
same. Camera TIFFs with a thumbnail page and two-page scans are concerned.
**Which files:** masters of page 0 of multi-page TIFFs, and TIFFs decoded
from them.
**What to do:** nothing for the image; encode again from the TIFF with
`--overwrite` if those tags matter to you.

### A resized copy of an RGB+IR scan — before v2.31.0-rc5 (#695)

**What:** the recompressor's derivative (resize, sharpening, colour
conversion) of a 4-sample film scan took the infrared as alpha: the resize
weighted the colour by it and the copy came out RGBA.
**Which files:** derivatives of RGB+IR scans.
**What to do:** make them again (the recompressor re-derives over its own
derivatives with `--overwrite`).

### A lossy master without its ICC in the codestream — before v2.31.0-rc5 (#693)

**What:** with `ICC_PNG_STRATEGY = cautious`, an ICC probe that could not
run (cjxl or djxl failed or timed out under load) was cached as "this
profile is unsafe": the lossy masters with that profile after it went out
without the ICC in the codestream (viewers show them in sRGB). The profile is
in their XMP and the decoder restores it: a TIFF restored from them is right.
**Which files:** lossy masters made from TIFFs with that strategy.
**What to do:** clear the ICC test cache (wizard menu 8, or
`--clear-icc-cache`) and, if the colours in viewers matter, encode those
masters again with `--overwrite`.

### A colour-converted 16-bit PNG carried its master's marks — before v2.31.0-rc5 (#691)

**What:** a 16-bit PNG the transcoder made from a JXL with `--to-srgb` or
`--icc-profile` carried the master's `jxlphoto-src`/`srcsum` marks, as a
faithful copy does. A later run decoding the same JXLs to 16-bit PNG with
`--delete-source --delete-skipped` found it ("SKIP (exists)") and deleted the
master. Since v2.31.0-rc5 such a PNG is a derivative (it never deletes, and
it carries `jxlphoto-derived` instead of those marks), and the delete gate
keeps a master whose PNG has another profile than the one the master carries
in its XMP — every master the TIFF encoder made. A JXL without it (one the
transcoder made from a JPEG or a PNG, or one from elsewhere) cannot be
judged that way. Rare: it takes a colour-converted 16-bit PNG and then a
deleting run over the same folder.
**Which files:** 16-bit PNGs made with `--to-srgb` or `--icc-profile`.
**How to tell:** the list of the 16-bit PNGs that carry a master's marks and
no derived mark, with their profile (one whose profile is not its master's is
a colour-converted one; a line that ends after the bar is a PNG with no
profile):

```
exiftool -m -r -ext png -if "$XMP-dc:Relation =~ /jxlphoto-src:/ and $XMP-dc:Relation !~ /jxlphoto-derived/ and $BitDepth == 16" -p "$Directory/$FileName | $ICC_Profile:ProfileDescription" "D:\Photos"
```

**What to do:** before a run with `--delete-source --delete-skipped` that
decodes JXLs to 16-bit PNG, delete those PNGs or make them again with
v2.31.0-rc5 or later (the same colour command with `--overwrite`).

### A temp folder with `%` in its path — before v2.31.0-rc3 (#687)

**What:** ExifTool reads a `%` in a file name as a format code. With a `%`
in the temp folder (`TEMP_DIR`, or Windows' TEMP when it is unset), the
encoder's copy of a TIFF's XMP block gave nothing: the master got only the
XMP fields ExifTool can write one by one, and the others (a SilverFast scan's
settings, for instance) were left out. Some other steps failed file by file.
Since v2.31.0-rc3 such a temp folder is refused at the start of every run.
**Which files:** masters made from TIFFs while the temp folder had a `%` in
its path.
**What to do:** nothing, unless your temp folder ever had a `%`; then encode
the masters made in that time again from their TIFFs, with `--overwrite`.

### A file held open by another program — before v2.31.0-rc3 (#686)

**What:** ExifTool answers a file it cannot open (another program holding it
without sharing for an instant: an antivirus, an indexer, a backup agent) with
an error, yet with exit status 0 when the same command wrote anything else.
When that hit the temporary file holding a TIFF's XMP block or its EXIF, the
master came out without them and the run said OK. Rare: it takes another
program holding that very file at that very moment.
**Which files:** masters made from TIFFs.
**How to tell:** the master shows no camera, lens or exposure data although
its TIFF has them, or lacks the TIFF's own XMP fields (rating, keywords, a
scanner's settings); its pixels and markers are there.
**What to do:** encode it again from its TIFF with `--overwrite`.

### EXIF values rounded — every version before v2.31.0 (#684)

**What:** the EXIF copied into an output went through ExifTool's printed
values: `MaxApertureValue` f/2.83 became f/2.8, a phone's `FocalLength`
6.62 mm became 6.6 mm, and the APEX shutter and aperture values were rounded
slightly. Pixels, dates, camera and lens names are not affected.
**Which files:** masters made from TIFFs, TIFFs decoded from them, and the
copies (JPEG, PNG, resized or converted JXL).
**What to do:** nothing is needed for viewing. For the exact values,
re-encode the masters from their TIFFs with v2.31.0 or newer and
`--overwrite`; a copy made from a master keeps what the master holds.

### The generated sRGB profile carried its creation time — before v2.31.0 (#685)

**What:** the sRGB profile embedded by the transcoder's `--to-srgb` and the
decoder's `--target-icc srgb` carried the moment it was made, so two otherwise
identical outputs differed in a few bytes. The colours are the same.
**What to do:** nothing.

### An alpha channel with nothing in it was dropped — v2.30.1-rc1 and older, with libjxl 0.13 (#670)

**What:** cjxl 0.13 drops an all-opaque alpha channel in a lossy encode; the
toolkit asks it to keep it since v2.30.1-rc2. A lossy master or copy of an
RGBA image (or of a scan whose 4th channel reached cjxl as alpha) came out
with 3 channels. No pixel of the picture changed.
**Which files:** lossy outputs of 4-channel images made with libjxl 0.13
(released 2026-11-12) by jxl-photo v2.30.1-rc1 or older.
**What to do:** re-encode those from the source with `--overwrite`.

### JPEG archives rebuilt only by djxl 0.13 — v2.30.1-rc1 and older, with libjxl 0.13 (#669)

**What:** with cjxl 0.13, the lossless archive of a 4:4:4 or grey JPEG was
marked for "LF smoothing": djxl 0.13 rebuilds the original JPEG bit for bit,
djxl 0.12 and 0.11 do not. Nothing was lost (the delete gate proved the
rebuild with the djxl installed).
**Which files:** lossless JPEG → JXL archives made with libjxl 0.13 by
v2.30.1-rc1 or older. They carry no history: they were made after
2026-11-12 (libjxl 0.13's release) by a jxl-photo older than v2.30.1-rc2
while libjxl 0.13 was installed. The proof for one archive: rebuild it with
djxl 0.12 (`djxl archive.jxl rebuilt.jpg`) and compare the result with the
original's MD5 in the folder's `checksums.md5`.
**What to do:** keep djxl 0.13 or newer, or archive those JPEGs again (the
original JPEG comes back with djxl 0.13).
**The same up to v2.31.0-rc4 (#694)** for an archive made while `cjxl
--version` did not answer in time (a busy PC): the run could not tell it had
cjxl 0.13 and left the flag out, without a word. Since rc5 the probe tries
again with more time and a run that still cannot tell says so. The same
proof (djxl 0.12 against `checksums.md5`) finds them.

### A grey copy kept its master's marks — v2.30.2-rc1 and older (#672)

**What:** a JPEG made from the grey page of a film scan (the infrared page)
kept the master's `jxlphoto-src`/`srcsum` and a broken XMP. It deletes
nothing; a later run refused to overwrite it.
**What to do:** delete such a JPEG and make it again.

### HDR gain-map XMP on files without a gain map; TIFF markers in JPEG/PNG — before v2.28.0 (#645, #646)

**What:** a lossy JXL, JPEG or PNG made from an Ultra HDR phone JPEG kept the
XMP that announces a gain map it does not hold; and every JPEG/PNG decoded
from a master carried the master's `jxlphoto-tifftag` markers (the IPTC and
Photoshop blocks in hex, up to 8 KB each).
**What to do:** nothing is needed; to clean them, make the copies again.

### IPTC-only fields not in the master — before v2.27.0 (#640)

**What:** a TIFF whose capture date, caption or keywords lived only in the
IPTC block (some SilverFast scans) gave a master without them, and a decoded
TIFF had no IPTC.
**What to do:** re-encode those masters from their TIFFs with `--overwrite`.

### InteropIndex lost — before v2.26.1 (#637)

**What:** PNGs, and JPEGs that went through ImageMagick, lost the EXIF
`InteropIndex` (which DCF colour space the camera used).
**What to do:** nothing is needed; make the copy again to have it.

### Copies of rotated JPEG archives turned twice — before v2.25.3 / v2.26.0 (#623, #634)

**What:** a JPEG, PNG or TIFF exported from the JXL of a portrait JPEG (a
phone or camera JPEG archived losslessly, or converted to a lossy JXL: cjxl
puts the orientation in the codestream both ways) came out rotated twice: the
pixels were already upright and the copied EXIF Orientation turned them again
(v2.26.0 also removes the XMP `tiff:Orientation` mirror). Masters made from
TIFFs are not affected.
**What to do:** export again with `--overwrite`, or reset the tag and its
mirror: `exiftool -Orientation#=1 -XMP-tiff:Orientation= -overwrite_original <file>`.

### IrfanView showed no EXIF — v2.17.0 to v2.19.0, and JPEG archives before v2.19.2 (#561, #562)

**What:** IrfanView reads the EXIF only from a plain Exif box near the start
of the file. Masters and their copies written by v2.17.0–v2.19.0 had the XMP,
which is long, before it; JPEG → JXL archives had their EXIF Brotli-compressed by cjxl. Other
viewers and ExifTool read both.
**What to do:** `jxl_recompressor.py --refresh-explorer-thumbnails` (wizard
menu 6) puts the Exif box first, in place; `jxl_jpeg_transcoder.py
--repair-jbrd` (menu 7) rewrites archives with plain boxes, the JPEG
unchanged. The archives carry no history: run the repair over the folders
they are in; it changes only the ones that need it.

### dc:Relation values doubled — v2.10.0 to v2.12.0 (#531)

**What:** a JXL from another program, recompressed, came back with each of
its own `dc:Relation` values twice. JXLs written by the toolkit were not
affected.
**What to do:** nothing is needed.

### Lossless JPEG archives that do not rebuild — v2.0.0 to v2.0.3 (#323)

**What:** the provenance marks written into a lossless JPEG archive made
`djxl --reconstruct_jpeg` fail for JPEGs that already had XMP (Lightroom and
Capture One exports). The pixels are there; the original JPEG does not come
back bit for bit until the archive is repaired.
**What to do:** `jxl_jpeg_transcoder.py --repair-jbrd` (wizard menu 7) finds
and repairs them. JPEG archives carry no history: run the repair over the
folders those versions wrote.

← [JXL Photo](../README.md) · [All pages](README.md)

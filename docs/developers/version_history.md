# Version history

← [JXL Photo](../../README.md) · [All pages](../README.md) · [For developers](README.md)

*A technical page, for looking something up. You don't need it to use JXL Photo: [the guide to the window](../window.md) is enough.*

Detailed notes for every release, newest first — the current one included.
The [main README](../../README.md) keeps a short summary of the current release;
per-release notes are also published as
[GitHub Releases](https://github.com/rsilvabr/jxl-photo/releases) (the notes of
the test releases whose GitHub pages were removed are in
[prerelease_archive.md](prerelease_archive.md)), and what to check when you
upgrade is in [upgrading.md](../upgrading.md).

For the complete list of individual fixes see
[bug_tracking_since_v1.0.md](bug_tracking_since_v1.0.md) and
[new_features_since_v1.0.md](new_features_since_v1.0.md).

## Release history

| Version | Date | Highlights |
|---------|------|------------|
| [v3.0.0-beta2](#v300-beta2) | 2027-01-01 | Test version, after v3.0.0-beta1. The window: several qualities side by side in *Compare*, masters up to distance 0.3, an event with a new name, JPEGs exported again, *Care of the archive*, Japanese. The scripts: a JXL that can be the only copy is written over only with a proof, also after its folder was renamed; another photo of the same name is named where it was skipped; menu 6 puts the camera data of any program's JXL where IrfanView reads it; modes 6 and 7 go through no link |
| [v3.0.0-beta1](#v300-beta1) | 2026-12-26 | Test version, after v2.31.3. The first with a window (Photos, Compare, Convert, Sync, Lists, Free up space, History); the Windows program and the scripts come from one repository; `--keep-folders`: mode 2 writes the same subfolders in another place; a dry run says how many outputs it would replace; originals set aside are no sources; a doubled XMP property and an EXIF orientation of 0 stop no conversion (#1145, #1146); 16-bit photos above some 178 megapixels are converted (#1147) |
| **[v2.31.3](#v2313)** | 2026-12-23 | Against v2.31.2: a smaller copy (a `--depth 8` or `--none` decode, a resized export) never replaces its master, and another photo under a used name is refused, by capture time and picture; undated scans are asked in a run that deletes (`--undated-other-scene`); the setup chooses which libjxl, ExifTool and ImageMagick run; the lossy pixel check asks for the worst part; SilverFast scans that name a camera come back without a flag; a choice that is gone stops the run; everything in the 6 development versions, and #1143–#1144 (#1111–#1144) |
| [v2.31.3-dev6](#v2313-dev6) | 2026-12-23 | Development version, not published (tag only). jxl-photo gets its own choice of which libjxl, ExifTool and ImageMagick run, before the PATH, with several registered versions; its setup takes a link or an archive when a download fails, prepares all that is missing, and opens in the Windows program too; with libjxl 0.11 no smaller copy lies on its side any more (#1140) |
| [v2.31.3-dev5](#v2313-dev5) | 2026-12-23 | Development version, not published (tag only). What the check of v2.31.3-dev4 found: the toolkit's own exports beside their masters are no "other photo" (#1138), a PNG that is the only copy is not written over (#1139); undated photos of another scene are refused or, on request, replaced (`--undated-other-scene`, #1130) |
| [v2.31.3-dev4](#v2313-dev4) | 2026-12-23 | Development version, not published (tag only). Another photo under the name of an existing output is refused, where it was called up to date or written over the older one (#1128–#1130); the pixel check asks for the worst part of the picture (#1131); a camera's maker note beside an EXIF on a later page comes back, and a TIFF whose note ExifTool cannot read is kept (#1133, #1134); three rare findings (#1135–#1137) and two minors of round 129 (#1126, #1127). |
| [v2.31.3-dev3](#v2313-dev3) | 2026-12-22 | Development version, not published (tag only). SilverFast's maker note, and one that is plain text, is carried byte for byte whatever camera the scan names (#1118, #1119); what a decode leaves out never stops it (#1120); a note left out is marked in its JXL (#1121); a restamp leaves the EXIF as it is (#1122); the recompressor never replaces a master by a smaller copy of it (#1123); setup never installs a Python (#1124); a long Motion Photo is said as what it is (#1125) |
| [v2.31.3-dev2](#v2313-dev2) | 2026-12-22 | Development version, not published (tag only). A `--depth 8` decode saved again at 16 bits is refused over its master too (#1111); the refusal says what the JXL holds, and names a TIFF the encoder does not convert as such |
| [v2.31.3-dev1](#v2313-dev1) | 2026-12-22 | Development version, not published (tag only). A copy made from a JXL that holds less than it never replaces that JXL, in the encoder (#1111) and in the transcoder (#1113); a `--none` TIFF carries one mark (#1112); a photo saved again while the run reads it (#1114, #1116); an in-place replacement is on the disk before the original goes (#1115); the words of `--restamp-moved` (#1117) |
| [v2.31.2](#v2312) | 2026-12-20 | Against v2.31.1: the same files from the same command lines; every photo that did not become a perfect JXL is named, with its reason (end of the run, `--summary-json`, the wizard's summary, `jxlphoto_not_perfect.txt`, a mark in the JXL); on request, its original is copied beside its JXL (`--on-imperfect complete\|all`, the wizard's *Imperfect photos* row) or moved there (`--move-originals`, TIFFs, in a run that deletes); the transcoder checks the pixels of every lossy JXL it writes; `--strip` with `--delete-source` refused; `--run-preset` exits 2 for a preset it refuses; a TIFF with layers and DNG private data converts again; the encode record names the distance cjxl really encoded at; everything in the 8 development versions (#1014–#1109) |
| [v2.31.2-dev8](#v2312-dev8) | 2026-12-20 | Development version, not published (tag only). The last pass before v2.31.2: a moved source's name goes at once, even while another program reads it (#1104); elsewhere than on Windows the last compare of a move also compares the change time (#1105); the battery's move checks expect the read-only fixture to stay; the wizard never says MOVED for a run whose expert flags send nothing (#1106); one WARNING for a source a moving run keeps, and no untrue hint (#1107); --move-originals refused where no original is sent (#1108); the words of the no-djxl refusal and of a held photo (#1109); the review's words and its tour; upgrading.md says what changes from v2.31.1 |
| [v2.31.2-dev7](#v2312-dev7) | 2026-12-19 | Development version, not published (tag only). The move of an original holds the photo and its copy while it compares them, so nothing else can change either before the photo is deleted, and checks the pixels of the photo's JXL first; a temp left by a kill during a copy is swept after the move too; the words say what moved; the wizard asks copy or move for the originals of imperfect photos (#1100–#1103) |
| [v2.31.2-dev6](#v2312-dev6) | 2026-12-19 | Development version, not published (tag only). `--move-originals`: in a run that deletes, the original of an imperfect photo is copied into its JXL's folder, compared byte for byte, and then its source is deleted (#1099) |
| [v2.31.2-dev5](#v2312-dev5) | 2026-12-19 | Development version, not published (tag only). A one-file run or a serve job on a recorded original says it was left out on purpose; `--run-preset` exits 2 for a preset it refuses before anything starts; the words of a recorded copy, and what a decision by size and date cannot see (#1095–#1098) |
| [v2.31.2-dev4](#v2312-dev4) | 2026-12-19 | Development version, not published (tag only). A file the record of sent originals names is never a photo of a run while its photo is there, in every job and layout; once its photo is gone it is left out while a file is at its output. Decided from the file system alone: no copy or photo is read whole to decide (#1089–#1094) |
| [v2.31.2-dev3](#v2312-dev3) | 2026-12-19 | Development version, not published (tag only). `--on-imperfect complete|all` copies the original of a photo that did not become a perfect JXL into the JXL's folder (never a move, its source stays, also in a run that deletes); a later run leaves that copy out of its sources and removes it once the photo has a perfect JXL; the wizard's review asks it as *Imperfect photos* (#1043–#1088) |
| [v2.31.2-dev2](#v2312-dev2) | 2026-12-18 | Development version, not published (tag only). Every photo that did not become a perfect JXL is named, with its class and reason: at the end of the run, in `--summary-json`, in the wizard's summary, in `jxlphoto_not_perfect.txt` and, for what a JXL leaves out, in the JXL; the transcoder checks the pixels of every lossy JXL it writes; the distance floor is known only for the libjxl versions measured (#1022–#1042) |
| [v2.31.2-dev1](#v2312-dev1) | 2026-12-18 | Development version, not published (tag only). `--strip` with `--delete-source` is refused; a TIFF with two things a JXL cannot hold converts again; the encode record names the distance cjxl really encoded at; a derivative run names the option that writes each skipped file |
| [v2.31.1](#v2311) | 2026-12-11 | Against v2.31.0: a damaged or cut-short TIFF, JPEG or PNG is an error, never converted nor deleted; every master carries an integrity record of its picture data; every output is read back and its metadata compared with its source's, what it cannot hold keeps the source and any other difference is the file's error; EXIF and XMP copied as stored (maker notes whole, no tag invented); a JPEG, PNG or JXL is deleted only after its pixels are compared, with a PSNR floor that goes by distance; what a conversion leaves out is said per file and keeps the source; a PNG's chunks and a TIFF's large private tags ride in the JXL; ExifTool 12.71 is the tested minimum (a warning); Ctrl+C lets the files in progress finish; everything in the 24 development versions (#765–#1013); v2.31.1-rc1 was prepared but never published |
| [v2.31.1-dev24](#v2311-dev24) | 2026-12-09 | Development version, not published (tag only). The metadata check decides: what an output cannot hold keeps its source, any other difference is the file's error; PNG exports through ImageMagick hold no copies of the metadata in text chunks; a copy of a JPEG archive keeps its profile's bytes (#995–#1013). |
| [v2.31.1-dev23](#v2311-dev23) | 2026-12-09 | Development version, not published (tag only). A staged output gone before its move is an error, a file that cannot be looked at is never taken for "not there", and a PNG's chunks ride in its JXL and come back in a PNG exported from it, a TIFF's large private tags and Photoshop block ride in a box of the master and come back byte for byte, and the lossy round-trip check asks more of a master the finer its distance (#978–#994). |
| [v2.31.1-dev22](#v2311-dev22) | 2026-12-09 | Development version, not published (tag only). The JPEG transcoder's lossy JXLs and its JPEG/PNG exports carry the source's EXIF and XMP as stored: maker notes whole, XMP values and namespaces as written; a JPEG's IPTC record and a profile cjxl described in its own terms ride as markers; a JPEG whose maker notes ExifTool cannot parse converts (#972–#977). |
| [v2.31.1-dev21](#v2311-dev21) | 2026-12-08 | Development version, not published (tag only). A recompressed JXL, a derivative and a file replaced in place carry the master's EXIF as stored: nothing rewritten, added or moved (#971); new `--exiftool-ignore-minor` for the recompressor. |
| [v2.31.1-dev20](#v2311-dev20) | 2026-12-08 | Development version, not published (tag only). The TIFF that comes back from a JXL carries each page's EXIF as the master holds it: nothing rewritten or added, a later page's own tags kept, the original's `Software` and `ImageDescription` no longer removed (#961–#965). |
| [v2.31.1-dev19](#v2311-dev19) | 2026-12-08 | Development version, not published (tag only). The master's EXIF is the TIFF page's own, as stored: nothing rewritten, added or left out by the copy; a later page without EXIF of its own carries page 0's and says so; a TIFF whose maker note ExifTool cannot parse is archived. |
| [v2.31.1-dev18](#v2311-dev18) | 2026-12-08 | Development version, not published (tag only). A conversion reads back the file it wrote and compares its metadata with its source's, tag by tag, and says how many differences it found in the log; a report only, nothing is refused, kept or deleted for it (#954). |
| [v2.31.1-rc1](#v2311-rc1) | 2026-12-08 | Prepared, never published (local tag only, no GitHub release; superseded by v2.31.1). Against v2.31.0: a damaged or cut-short TIFF, JPEG or PNG is an error, never converted nor deleted; every master carries an integrity record of its picture data; a JPEG, PNG or JXL is deleted only after its pixels are compared; what a conversion leaves out is said per file and keeps the source; a file that could not be read is never taken for one without a mark; the TIFF that comes back keeps each page's own tags; Ctrl+C lets the files in progress finish; the wizard says and sends what the script does; everything in the seventeen development versions (#765–#953) |
| [v2.31.1-dev17](#v2311-dev17) | 2026-12-08 | Development version, not published (tag only). What a lossy JPEG or PNG → JXL does not carry (a comment, a phone's own APP segments, Photoshop resources other than IPTC, images an MPF index does not call previews; a PNG's `pHYs`, `tIME` or text chunks) and what a TIFF's JXL does not hold (layers, a Photoshop block over 4 KB, DNG private data) is said per file and keeps the source; a lossy ICC blob is compared in its own profile (#948–#953). |
| [v2.31.1-dev16](#v2311-dev16) | 2026-12-08 | Development version, not published (tag only). Every JXL encoded from pixels carries an integrity record of its picture data (`jxlphoto-codesum`): a master changed on the disk since it was written is an error, never decoded, replaced in place or taken as proof for a delete; a 16-bit PNG with `sBIT` of 1 or 2 bits is compared exactly (#946–#947). |
| [v2.31.1-dev15](#v2311-dev15) | 2026-12-07 | Development version, not published (tag only). A damaged or cut-short JPEG or PNG converted with `--force-convert` is an error and is never converted nor deleted; before a JPEG or PNG is deleted its JXL is decoded and compared with it; a 16-bit PNG export is proven whole and pixel-identical to its JXL before the JXL is deleted (#942–#945). |
| [v2.31.1-dev14](#v2311-dev14) | 2026-12-07 | Development version, not published (tag only). A damaged or cut-short TIFF (a strip missing or past the end of the file, a Deflate strip that does not inflate whole, a chain of pages cut) is an error and is never converted nor deleted: tifffile filled the missing part with zeros. The decoder deletes a JXL only when the TIFF it wrote reads back with the same pixels; a float TIFF is never called pixel-identical (#937–#941). |
| [v2.31.1-dev13](#v2311-dev13) | 2026-12-01 | Development version, not published (tag only). In modes 6/7 of the transcoder, a JPEG in a renamed `EXPORT_JPEG_FOLDER` is taken for a recovered copy only when its content proves it; another photo of the same name stops the run on the duplicate output (exit 2), as before dev12 (#915). |
| [v2.31.1-dev12](#v2311-dev12) | 2026-12-01 | Development version, not published (tag only). A relative input works in every mode (modes 6/7 found nothing, a name starting with `#`, `-` or a space failed); a long temp folder no longer fails the decodes; a folder whose name ends in a space or a dot is named; the tools' own folders renamed in the settings file are skipped; the transcoder's `--workers 0` exits 2; the decoder's summary counts the original TIFFs it refused; the wizard refuses a policy 'ask' typed in the expert flags and keeps a value chosen in Settings (#897–#914). |
| [v2.31.1-dev11](#v2311-dev11) | 2026-12-01 | Development version, not published (tag only). A TIFF that cannot be read is an error (exit 1); the recompressor's output folder inside its input works again from the second run on when the marks prove each file there is a copy of a master; one unreadable file no longer holds every in-place file; a file or folder named "truncated" or "[minor]" is no longer taken for an ExifTool message; temps and staging leftovers are removed only when old enough; a checksums.md5 made by `md5sum` no longer fails a recovery; four recompressor guards leave the settings file (#877–#896). |
| [v2.31.1-dev10](#v2311-dev10) | 2026-11-30 | Development version, not published (tag only). Exports and lineage: an 8-bit export with a colour conversion is converted from 16 bits; a lossy JPEG → JXL keeps its IPTC fields in the XMP and its encode record; an upright export drops the lying EXIF thumbnail; a caption that starts like a record is kept; a PNG follows its master's depth; a recompression puts other programs' boxes back (#864–#876). |
| [v2.31.1-dev9](#v2311-dev9) | 2026-11-30 | Development version, not published (tag only). The TIFF that comes back is the TIFF that went in: each page keeps its own resolution, EXIF and XMP; the whole IPTC block and numeric private tags travel in the master; a Capture One export comes back with its preview page rebuilt; `--matrix` refuses what it cannot decode; the decoder keeps each page's bit depth by default (#849–#863). |
| [v2.31.1-dev8](#v2311-dev8) | 2026-11-30 | Development version, not published (tag only). The wizard says and sends what the script does: a word in the expert flags no longer becomes the output folder, a delete set at the top of a script asks the HHMM, an adoption without the scan is never saved with a job, the effort/quality/distance of a new job follow the scripts' settings, a manifest row that stops goes on to the next, the settings file and two open windows keep every preset (#813–#848). |
| [v2.31.1-dev7](#v2311-dev7) | 2026-11-30 | Development version, not published (tag only). Only a faithful copy proves a source archived, and a file of another origin is not written over: a JPEG archive is never adopted as a TIFF's master, a reduced TIFF (`--depth 8`, `--matrix`, `--basic`) never deletes its master in a later run, an export never comes back over the JXL it came from; the recompressor's check of outputs already there runs in parallel (#799–#812). |
| [v2.31.1-dev6](#v2311-dev6) | 2026-11-30 | Development version, not published (tag only). Every delete and every swap asks again, right before it acts, whether the file it judged is still that file; a copy out of staging to another drive is read back in every run (`VERIFY_STAGING_COPY`); a deleting or in-place recompression checks its pixels (#788–#798). |
| [v2.31.1-dev5](#v2311-dev5) | 2026-11-30 | Development version, not published (tag only). A file whose XMP ExifTool cannot parse is "cannot tell" for every reader: never written over, never deleted on its word; a failed ICC test or version probe is no longer remembered (#780–#787). |
| [v2.31.1-dev4](#v2311-dev4) | 2026-11-30 | Development version, not published (tag only). A file that could not be read is no longer taken for one without a record: a JPEG archive held by another program for an instant, a float JXL without jxlinfo, a decoded TIFF without a pixel record, a PNG export retouched in ImageMagick are kept or refused (#770–#779). |
| [v2.31.1-dev3](#v2311-dev3) | 2026-11-28 | Development version, not published (tag only). `--delete-source` keeps a TIFF encoded above distance 0.1 (`MASTER_MAX_DISTANCE`): its JXL is written, but it is not an archive of the TIFF. |
| [v2.31.1-dev2](#v2311-dev2) | 2026-11-27 | Development version, not published (tag only). A Ctrl+C lets the files in progress finish (the tools no longer receive it); the transcoder's JPEG/PNG exports record their image data and an edited one is not written over; `setup` says what Windows really starts. |
| [v2.31.1-dev1](#v2311-dev1) | 2026-11-27 | Development version, not published (tag only). The manifest table's OK and ovw counted like the other scripts; `jxl_photo.py setup`; on Python 3.13+ a codec's input written without a thread (#765, #766) |
| [v2.31.0](#v2310) | 2026-11-23 | Faster with the same files: archiving, decoding and deleting 18–22 %, sRGB copies 8–38 %, recompression 15 %; deletes hardened in many edge cases (colour-converted exports, JPEG archives, Motion Photos, multi-page documents, Ctrl+C); film scans (VueScan RGB + infrared, grey profiles); exact EXIF values; `--serve` and `--verify-roundtrip` for programs; a temp folder with `%` or a TMP of 261+ characters refused; everything in the eight test releases (#684–#764) |
| [v2.31.0-rc8](#v2310-rc8) | 2026-11-23 | Pre-release. The fixes of a sweep of rc7 by sibling rules (#746–#764): a delete keeps the source in more cases — a profile that could not be read, an export the run did not write, a Motion Photo, a copy out of staging that changed, more channels than one alpha; multi-page groups stay whole after a Ctrl+C or a page held open; long output paths, another program's bare JXL and three wizard paths no longer stop a run; everything in v2.31.0-rc7 |
| [v2.31.0-rc7](#v2310-rc7) | 2026-11-22 | Pre-release. The fixes of a targeted review of the parts the sweeps had not read in full (#729–#745): VueScan's RGB+IR scans no longer have their infrared taken for transparency, a grey profile is really tested, no copy of a scan's infrared page; `--provenance adopt` no longer stamps another photo's archive; the JPEG recovery deletes an archive only on its checksum, neither a 16-bit PNG nor a decode to TIFF replaces a master or a JPEG archive they cannot hold whole, JPEG exports are not archived; auto mode's `--sync` resume and "convert to sRGB" work on JPEG archives; everything in v2.31.0-rc6 |
| [v2.31.0-rc6](#v2310-rc6) | 2026-11-22 | Pre-release. The fixes of a second sweep, of rc5 (#712–#728): a later page of a multi-page TIFF no longer comes out with the orientation "Rotate 180" (rc5's own bug); a manifest's "no" to deleting converted originals reaches every row, a missing Source no longer stops the other rows, file rows of one output are caught; settings changed in the wizard reach the next job, a preset keeps its marker, a delete typed in the expert flags gets [D]'s checks; plain JXL → JXL recompression 15 % faster; everything in v2.31.0-rc5 |
| [v2.31.0-rc5](#v2310-rc5) | 2026-11-22 | Pre-release. The fixes of a full sweep of rc4 (#690–#711): a colour-converted JPEG/PNG never deletes its master, a JPEG archive is never deleted by a decode of its pixels, an unreadable encode record leaves the file alone, a failed check before a delete is an error; Ctrl+C finishes the files in progress; each wizard task remembers its own values; cjxl's threads shared among the encodes and the Explorer thumbnail made from the image in memory, faster with the same files; everything in v2.31.0-rc4 |
| [v2.31.0-rc4](#v2310-rc4) | 2026-11-22 | Pre-release. A tool's error message on one line with its whole cause; a TMP of 261 characters or more refused (on Windows such a process hangs when it starts any program); `jxl_photo.py encode` and the other script commands start 35–40 ms sooner; everything in v2.31.0-rc3 |
| [v2.31.0-rc3](#v2310-rc3) | 2026-11-22 | Pre-release. ExifTool kept open and the decoder's TIFF metadata written once: archiving, decoding and deleting runs 18–22 % faster; EXIF values copied exactly; `--serve` for programs that convert file by file; the failed files repeated at the end; a temp folder with `%` refused; a known-issues page; everything in v2.31.0-rc2 |
| [v2.31.0-rc2](#v2310-rc2) | 2026-11-20 | Pre-release. sRGB copies (`--output-icc`) converted in Python and handed to cjxl in memory: 8–38 % faster depending on the temp folder's disk, the same copies; everything in v2.31.0-rc1 |
| [v2.31.0-rc1](#v2310-rc1) | 2026-11-20 | Pre-release. `--verify-roundtrip` without `--delete-source` checks every page of a TIFF → JXL run before it takes its final name (it used to check only before a deletion); photo-backup's encode command relies on it |
| [v2.30.2](#v2302) | 2026-11-15 | Everything in the two test releases: copies, decodes to TIFF and the check before a delete take between half and a third of the time for a 45 MP photo; far less written to the disk (archiving a 45 MP photo: 79 MB instead of 520 MB); planning reads a few KB per JXL; the same files byte for byte; a grey resized JPEG copy marked as one |
| [v2.30.2-rc2](#v2302-rc2) | 2026-11-14 | Pre-release. Resized copies, decoded TIFFs and deleting runs no longer write a full-size temporary image per photo; a new master is written once instead of seven times; planning reads a few KB of each JXL instead of the whole file — the same files, byte for byte; a grey resized JPEG copy is marked as one (round 87, 8 fixes) |
| [v2.30.2-rc1](#v2302-rc1) | 2026-11-14 | Pre-release. The Explorer thumbnail no longer writes the whole decoded image to the temp folder: the same thumbnails, much faster when the temp folder sits on a slow disk (round 86, 1 fix) |
| [v2.30.1](#v2301) | 2026-11-14 | Everything in the two test releases: the wizard's checks read every option the run gets; libjxl 0.13.0 supported (JPEG archives every libjxl rebuilds bit for bit, alpha kept) |
| [v2.30.1-rc2](#v2301-rc2) | 2026-11-14 | Pre-release. Tested with libjxl 0.13.0: with it, a lossless JPEG archive is still rebuilt bit for bit by every djxl since 0.11, and a lossy encode keeps an all-opaque alpha channel (round 85, 2 fixes) |
| [v2.30.1-rc1](#v2301-rc1) | 2026-11-13 | Pre-release (test releases are now named `-rcN`). The wizard's manifest check and delete preview read every flag the run gets (resize, output folder name, expert flags); a file row in mode 2 with an empty Destination converts; the count and the check of a JPEG ↔ JXL run as fast as before v2.30.0 (round 84, 6 fixes) |
| [v2.30.0](#v2300) | 2026-11-13 | Archiving a TIFF takes about half the time (one ExifTool process per file); everything else in v2.30.0_beta1 (flags written in full, the libjxl version in the history); the wizard asks the scripts where each output goes; modes 6/7 of the decoder and the transcoder with an output folder land next to the library's own export folder; `--help` with its output in a file (round 83, 8 fixes) |
| [v2.30.0_beta1](#v2300_beta1) | 2026-11-13 | Pre-release. A file's metadata written by one ExifTool process (archiving about twice as fast); flags must be written in full; the History names the libjxl version; a PNG named `.jpg` refused by the lossless JPEG transcode |
| [v2.29.1](#v2291) | 2026-11-13 | The code the scripts share lives in one file, `jxl_photo_common.py` (a release is six files); yes/no answers read the same way on both wizard screens; the scripts' detail lines reach the log file; the delete gates' code reorganized and tested directly |
| [v2.29.0_beta1](#v2290_beta1) | 2026-11-12 | Pre-release. The code the scripts share lives in one file, `jxl_photo_common.py`, which ships next to them: a release is six files that go together. No change in behaviour |
| [v2.28.0](#v2280) | 2026-11-11 | A small Photoshop resource block of a TIFF comes back in the decoded TIFF; JPEG/PNG copies no longer carry the TIFF-tag markers; no copy is made of a camera TIFF's own thumbnail page; resized copies work in a folder named like `100%off` (round 80, 6 fixes) |
| [v2.27.1](#v2271) | 2026-11-11 | A lossy JPEG → JXL never deletes a JPEG whose HDR gain map (Ultra HDR phone photos) the JXL does not hold, and says which files have one; the way out of unparseable maker notes named for more exiftool wordings (round 79, 1 fix) |
| [v2.27.0](#v2270) | 2026-11-11 | A TIFF's IPTC data reaches the master (copied into the XMP where it is missing) and comes back byte for byte in the decoded TIFF; the encoder's sync skips a TIFF with a newer date and the same content; a lossy JPEG → JXL of a JPEG with a broken thumbnail IFD converts (round 78, 3 fixes) |
| [v2.26.1](#v2261) | 2026-11-10 | A JXL made from a rotated JPEG is shown the right way up even without `jxlinfo`; PNGs and turned-back JPEGs keep the camera's `InteropIndex`; one exiftool run less per JXL → JPEG (round 77, 2 fixes) |
| [v2.26.0](#v2260) | 2026-11-10 | A JPEG decoded from the JXL of a rotated JPEG comes back as the camera wrote it (`JPEG_ORIENTATION`, `--jpeg-orientation`); JXL → PNG of camera JPEGs, and resize/colour conversion of sources with the standard sRGB profile, work; the decoder's opt-in `--exiftool-ignore-minor` (round 76, 6 fixes) |
| [v2.25.3](#v2253) | 2026-11-10 | A JXL made from a rotated JPEG decodes upright; `--delete-source` keeps layered TIFFs and float/animated JXLs; 10/12-bit TIFFs refused; a failed move out of staging is an error; the wizard follows the recompressor's policies (round 75, 10 fixes) |
| [v2.25.2](#v2252) | 2026-11-10 | Two runs at once never write over each other's output; a lossy JXL → JPEG/PNG `--sync` leaves a same-named camera JPEG/PNG alone; every script flushes an output to disk before deleting its source (round 74, 5 fixes) |
| [v2.25.1](#v2251) | 2026-11-08 | The new-release notice is kept by the background check and shown on the next start; `D` checks for releases; `TEMP_DIR` checked before every run (round 73, 2 fixes) |
| [v2.25.0](#v2250) | 2026-11-06 | The TIFF's byte order (II/MM) kept in the master, its copies and the decoded TIFF; a JPEG copy records its quality, so a new quality redoes it |
| [v2.24.0](#v2240) | 2026-11-06 | The encode record leaves the Title (`dc:description`) for `xmpMM:History`; 8-bit TIFFs archived lossless at `d=0.1` and below; typical file sizes next to every distance in the wizard; everything in v2.24.0_beta1 |
| [v2.24.0_beta1](#v2240_beta1) | 2026-11-06 | Pre-release. 8-bit TIFFs archived lossless at `d=0.1` and below (`--eight-bit-distance`); the wizard shows the typical file size next to every distance; `d=0.7` and `d=5` in the lists |
| [v2.23.0](#v2230) | 2026-11-05 | Derivatives ~35-40% faster; `--export-jpeg-folder` names the JPEG/PNG folder of modes 6/7; the wizard's screens in tables, a clearer review; the update check never makes the menu wait; jxl-thumb recommended over Microsoft's extension (round 72, 5 fixes) |
| [v2.22.5](#v2225) | 2026-11-04 | Distances up to 25 (cjxl's own limit), not 15 |
| [v2.22.4](#v2224) | 2026-11-04 | "Make smaller or resized JXL copies" offers named distances in cjxl's recommended range (0.5, 1, 2, 3) |
| [v2.22.3](#v2223) | 2026-11-04 | The 8-bit/16-bit tip under the distance list; the film-scan line points to the review's Film scans row |
| [v2.22.2](#v2222) | 2026-11-04 | The wizard names each distance (lossless, finest lossy, near-lossless, high-quality lossy, visually lossless for viewing) and shows the film-scan distance on the review screen |
| [v2.22.1](#v2221) | 2026-11-04 | Every wizard question on the same question layer as the New job (the mode step, Settings, presets, manifests, the maintenance menus); same questions, same order |
| [v2.22.0](#v2220) | 2026-11-04 | The wizard by task: a New job asks what to do, where and how, then one review screen with every option; presets carry over and still run on older copies; a JXL → JPEG never deletes the JXL; modes 6/7 anchor below the input; a notice when a newer release is out (round 71, 8 fixes) |
| [v2.22.0_beta1](#v2220_beta1) | 2026-11-04 | Pre-release. The wizard reaches every script option (the summary's "all options" screen), menus for renamed folders, the ICC test cache and the scripts' own settings; a JXL → JPEG never deletes the JXL; modes 6/7 anchor below the input and leave derivatives out (round 71, 8 fixes) |
| [v2.21.0](#v2210) | 2026-11-04 | The rest of the 2026-11-03 audit: a direct JXL → JPEG/PNG of a cautious-strategy master carries its real colour profile; less memory per worker in the encoder and the decoder; a failed metadata copy keeps the source (round 70, 18 fixes) |
| [v2.20.0](#v2200) | 2026-11-03 | Hardening from a full-repo audit: an output whose provenance record exiftool could not read is refused, not overwritten; modes 6/7 of the decoder and the recompressor skip the other scripts' folders; the planning phase reports progress; the wrapper builds every command from one option registry (round 69, 5 fixes) |
| [v2.19.2](#v2192) | 2026-11-03 | IrfanView shows the EXIF of JPEG → JXL files (plain metadata boxes; `COMPRESS_METADATA_BOXES` to keep them compressed); menu option 8 repairs older ones in place (round 68, 1 fix) |
| [v2.19.1](#v2191) | 2026-11-02 | IrfanView shows the EXIF of new JXLs again; menu option 9 repairs files written by v2.17.0–v2.19.0 in place (round 67, 1 fix) |
| [v2.19.0](#v2190) | 2026-11-02 | The original ICC profile's copy moves out of XMP CreatorTool ("creator software") into a `jxlphoto-iccprofile` marker; files written by older versions are still read |
| [v2.18.1](#v2181) | 2026-11-01 | A recompressor sync plans only what it will process: up-to-date files are skipped without being read |
| [v2.18.0](#v2180) | 2026-10-29 | Runs that delete TIFFs check every JXL's pixels first (`VERIFY_ROUNDTRIP` on by default); everything in v2.18.0_beta1 |
| [v2.18.0_beta1](#v2180_beta1) | 2026-10-29 | Pre-release. Runs that delete TIFFs check every JXL's pixels first (`VERIFY_ROUNDTRIP` on by default); hardening around lossless JPEG archives, thumbnail pages, in-place edits and temp folders outside the Windows code page (round 66, 10 fixes) |
| [v2.17.0](#v2170) | 2026-10-24 | Film scans archived lossless by default (`SCAN_DISTANCE`) and never recompressed lossy unless asked (`--on-scan`); everything in v2.17.0_beta1 |
| [v2.17.0_beta1](#v2170_beta1) | 2026-10-23 | Pre-release. Film scans keep what their scanner software needs: the XMP is copied whole, private TIFF tags are kept; `--thumbnail-mode auto` (default) keeps thumbnail pages except Capture One's (round 64, 2 fixes) |
| [v2.16.2](#v2162) | 2026-10-23 | A deleting JPEG → JXL run no longer keeps a JPEG because two workers finished at once (round 63, 1 fix) |
| [v2.16.1](#v2161) | 2026-10-23 | A run killed at the wrong moment no longer leaves a temp file beside the output (round 62, 1 fix) |
| [v2.16.0](#v2160) | 2026-10-22 | Explorer thumbnails: lossless JXLs show in Explorer in milliseconds with jxl-thumb (`EXPLORER_THUMBNAIL`, menu option 9 for existing files); a menu tip about JXL thumbnails; two wizard display fixes (round 61) |
| [v2.15.2](#v2152) | 2026-10-22 | Paths of 260+ characters convert instead of failing; a deleting auto-mode transcoder run leaves JXLs alone unless told to decode; a derivative run says how many files got no derivative (rounds 59–60, 3 fixes) |
| [v2.15.1](#v2151) | 2026-10-17 | `--delete-skipped` keeps a source replaced since its output was written; in-place recompression never overwrites a version written during the run (round 58, 2 fixes) |
| [v2.15.0](#v2150) | 2026-10-16 | `--restamp-then-sync`: a scheduled sync fixes renamed folders' records first; the D50 patch's `auto` decides from the profile, no exiftool call; the space preflight counts only what the run writes; planning-time exiftool batches no longer time out on a slow disk (rounds 56–57, 2 fixes) |
| [v2.14.0](#v2140) | 2026-10-13 | The overwrite guard can be turned off (`--no-overwrite-guard`) for libraries with renamed folders; clearer refusal messages; `--restamp-moved`; resized derivatives use many more workers (round 55, 4 fixes) |
| [v2.13.0](#v2130) | 2026-10-13 | Every output records the toolkit version that wrote it (`xmpMM:History`); `--version` in all five scripts; the wrapper warns about scripts from different releases; recompressor no longer doubles a third-party JXL's `dc:Relation` (round 54, 1 fix) |
| [v2.12.0](#v2120) | 2026-10-12 | `--embed-thumbnail` removed: no viewer tested (Explorer, XnView MP, IrfanView) reads an EXIF thumbnail in a JXL; the flag stays accepted and only warns |
| [v2.11.0](#v2110) | 2026-10-11 | The recompressor's regeneration guard counts the loss before the toolkit (origin `jpeg`/`jxl-lossy`/`jxl`); third-party JXLs recorded as `jxl-lossy`/`jxl-lossless`; one provenance pair in transcoder outputs (round 53, 1 fix) |
| [v2.10.0](#v2100) | 2026-10-10 | New JXLs record where their first master came from (`jxlphoto-origin`: `tiff8`/`tiff16`, `jpeg`, `png8`/`png16`, `jxl`), written once and carried forward |
| [v2.9.0](#v290) | 2026-10-10 | Recompressor: cjxl slots apart from the workers — big-memory encodes stay busy while extra workers prepare the next files; `WORKER_MEMORY_FRACTION` 1.0 (round 52, 1 fix) |
| [v2.8.2](#v282) | 2026-10-09 | The wizard's defaults follow the settings at the top of each script (round 51, 1 fix) |
| [v2.8.1](#v281) | 2026-10-08 | The rest of the 2026-10-08 audit: a scan's IR channel keeps its role, an edited decode is left alone, smaller hardening (round 50, 7 fixes) |
| [v2.8.0](#v280) | 2026-10-08 | Overwrites check whose output they replace (all four scripts, every mode); scans keep their colours when recompressed; more delete-gate edge cases closed; workers capped by physical RAM too; round-49 audit (25 fixes) |
| [v2.7.0](#v270) | 2026-10-06 | Recompressor derivatives re-derived when distance/effort change; per-file exiftool calls get the codec timeout (all four scripts); the planning phase counts its progress |
| [v2.6.2](#v262) | 2026-10-05 | The recompressor announces and times its planning phase instead of minutes of silence |
| [v2.6.1](#v261) | 2026-10-05 | Every codec call without reader threads (encoder, decoder, transcoder); error messages keep the failing line; `--multipage-mode ignore` sized for the memory cap; `JXLPHOTO_LOG_DIR` |
| [v2.6.0](#v260) | 2026-10-05 | `--workers` capped by memory (encoder, recompressor); no subprocess hang when memory runs out; scheduled runs keep their window open |
| [v2.5.0](#v250) | 2026-10-02 | `--exclude-folders`; `--delete-skipped` proves the pairing in every mode; round-43 audit (31 fixes) |
| [v2.4.0](#v240) | 2026-09-27 | Per-row export columns in manifests (`ExportMarker`/`ExportSubfolder`/`ExportJxlFolder`), generator writes them for mode-6/7 rows, per-row (nesting-aware) collision scan |
| [v2.3.0](#v230) | 2026-09-26 | Resize + output sharpening for derivatives, per-row manifest options, transcoder AdobeRGB; table-curve ICC profiles decode with correct colours |
| [v2.2.0](#v220) | 2026-09-24 | Colour-converted 16-bit derivatives (`--output-icc`), `--export-jxl-folder`, distance floor per cjxl version; audits 37–40 (88 fixes) |
| [v2.1.1_beta1](#v211_beta1) | 2026-09-20 | Pre-release, superseded by v2.2.0 |
| [v2.1.0](#v210) | 2026-09-20 | New `jxl_recompressor.py`: shrink a JXL archive, refusing counterproductive re-encodes |
| [v2.0.3](#v203) | 2026-08-23 | JXL → JPEG delete gates bound to content, not names; 32 fixes |
| [v2.0.2](#v202) | 2026-08-19 | Re-archiving a multi-page scan no longer repeats a page |
| [v2.0.1](#v201) | 2026-08-13 | Delete machinery audited against real scans; 6 fixes |
| [v2.0.0](#v200) | 2026-08-09 | Archive and replace: `--delete-source` in every mode, provenance markers |
| [v1.9.1](#v191) | 2026-08-02 | Mode 6/7 manifests start immediately (collision scan skipped where it cannot find anything) |
| [v1.9.0](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.9.0) | 2026-08-01 | Disk-space preflight, full-disk abort, scan progress, staging cleanup |
| [v1.8.4](#v184) | 2026-07-28 | `--run-preset NAME` runs a saved preset unattended |
| [v1.8.3](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.8.3) | 2026-07-28 | Named presets, repeatable manifests, configurable default distance, run summary |
| [v1.8.2](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.8.2) | 2026-07-27 | Audit + real-batch fixes; multi-page default is now `split` |
| [v1.8.1](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.8.1) | 2026-07-26 | Audit release: data-safety hardening, multi-page reconstruction v2 |
| [v1.8.0](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.8.0) | 2026-07-18 | libjxl v0.12 support, output integrity verification |
| [v1.7.2](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.7.2) | 2026-07-18 | Wrapper delete confirmation unstuck; Exif/XMP before the codestream |
| [v1.7.1](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.7.1) | 2026-07-13 | Cautious ICC strategy (round-trip test + cache), `.jfif`/`.jpe` support |
| [v1.7.0](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.7.0) | 2026-07-12 | Multi-page TIFF support |
| [v1.6.0](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.6.0) | 2026-07-05 | Audit-driven fixes: staging concurrency, wrapper routing, CMYK rejection |
| [v1.5.3](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.5.3) | 2026-04-15 | Full Auto Mode, PNG bit depth, 8-bit TIFF black-image fix |
| [v1.4](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.4) | 2026-04-11 | JXL → JPEG workflow |
| [v1.3](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.3) | 2026-04-11 | Auto Mode (beta), manifests, embedded JPEG thumbnail |
| [v1.2](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.2) | 2026-04-05 | Basic/None decode modes, ICC mode selector |
| [v1.1](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.1) | 2026-04-05 | D50 patch modes, metadata strip |
| [v1.0](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.0) | 2026-04-02 | First stable release — TIFF and JPEG → JXL with ICC preservation |

GitHub release notes before v1.8.2:
[v1.8.1](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.8.1) ·
[v1.8.0](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.8.0) ·
[v1.7.2](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.7.2) ·
[v1.7.1](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.7.1) ·
[v1.7.0](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.7.0).
Internal cleanups up to v1.8.1: [code_quality_refactoring.md](code_quality_refactoring.md).

## Tags without a release

Tags that never became a release or a pre-release were removed on 2026-12-11. Each pointed at the commit below, which stays in the history. The development builds of v2.31.3, v2.31.2 and v2.31.1 are listed in their own tables: [v2.31.3](#development-builds), [v2.31.2](#development-builds-1), [v2.31.1](#development-builds-2).

| Tag | Commit | Date |
|---|---|---|
| v1.01 | [`00d1d5a`](https://github.com/rsilvabr/jxl-photo/commit/00d1d5a9803c90bf03bd8d1c9b37b619b6cc10df) | 2026-04-04 |
| v1.4.1 | [`94bb0d9`](https://github.com/rsilvabr/jxl-photo/commit/94bb0d93e827de2962075de95da6b99ba233f64f) | 2026-04-12 |
| v1.4.2 | [`f9dce52`](https://github.com/rsilvabr/jxl-photo/commit/f9dce521faaab2567408845afd770f11c52a19c9) | 2026-04-12 |
| v1.4.3 | [`3a2ff6d`](https://github.com/rsilvabr/jxl-photo/commit/3a2ff6d9c6bcc0e12f385624322a66dc2e962615) | 2026-04-12 |
| v1.5.0.1 | [`373eba1`](https://github.com/rsilvabr/jxl-photo/commit/373eba14435d428445a41e21c6b0a80d95174ded) | 2026-04-12 |
| v1.5.2.1 | [`76e1913`](https://github.com/rsilvabr/jxl-photo/commit/76e19138f25492c56529b9886ef05a5e971f7f74) | 2026-04-13 |
| v1.7.0_beta | [`72c0ebf`](https://github.com/rsilvabr/jxl-photo/commit/72c0ebf47bde4e550a6e3a15a2791c033f267057) | 2026-07-12 |
| v1.7.1_beta | [`04c0f23`](https://github.com/rsilvabr/jxl-photo/commit/04c0f2347d1f39dab06ec1d14b3ae4c48a0063b3) | 2026-07-12 |
| v1.7.1_beta2 | [`586f3dc`](https://github.com/rsilvabr/jxl-photo/commit/586f3dcd4cad95814f85e8cf5e462381301ae2b7) | 2026-07-12 |
| v1.7.1_beta3 | [`c1f569f`](https://github.com/rsilvabr/jxl-photo/commit/c1f569fc9570816f0293d201a3024a5a411e9a04) | 2026-07-12 |
| v1.7.1_beta4 | [`936ac1b`](https://github.com/rsilvabr/jxl-photo/commit/936ac1b2f8358dee280d97fe413ca42176f448b1) | 2026-07-12 |
| v1.7.1_beta5 | [`817950f`](https://github.com/rsilvabr/jxl-photo/commit/817950f6e1e48588595966bfa4981ed636cd8998) | 2026-07-12 |
| v1.7.1_beta6 | [`6a8156b`](https://github.com/rsilvabr/jxl-photo/commit/6a8156b935acbaadde6008dd21b10af70ae9c24f) | 2026-07-12 |
| v1.7.1_beta7 | [`bc3be7f`](https://github.com/rsilvabr/jxl-photo/commit/bc3be7f65eec06f10c6f05f0db2fe725eecfb16e) | 2026-07-12 |
| v1.8.1_before_update | [`4e0ebdd`](https://github.com/rsilvabr/jxl-photo/commit/4e0ebdd81fdded44bc5a800e8832701dc81e05f7) | 2026-07-26 |
| v1.8.1_beta1 | [`2a708ad`](https://github.com/rsilvabr/jxl-photo/commit/2a708ade147665f12211d4a91f6edf256d4b7eff) | 2026-07-19 |
| v1.8.3_beta1 | [`1db899c`](https://github.com/rsilvabr/jxl-photo/commit/1db899c420c28a0812fcb885a3ac21c428190cf5) | 2026-07-27 |
| v1.8.4_beta1 | [`bc4fac8`](https://github.com/rsilvabr/jxl-photo/commit/bc4fac8cb433585d7c2d43b676a4e87275ece757) | 2026-07-28 |
| v1.9.0_beta1 | [`4d9e290`](https://github.com/rsilvabr/jxl-photo/commit/4d9e2900073203800975e922eea4b45917c3f359) | 2026-07-31 |
| v1.9.0_beta2 | [`0469e87`](https://github.com/rsilvabr/jxl-photo/commit/0469e879182e451cb9a4a81a6208c707b7b163e8) | 2026-08-01 |
| v1.9.0_beta3 | [`66e733b`](https://github.com/rsilvabr/jxl-photo/commit/66e733b94d4d6a38a35f6ed473674da116c8669c) | 2026-08-01 |
| v2.1.1_beta1 | [`f4e0d0f`](https://github.com/rsilvabr/jxl-photo/commit/f4e0d0f813870906e6a2769bd920ad9a592c172d) | 2026-09-20 |
| v2.17.0_beta1 | [`546b82d`](https://github.com/rsilvabr/jxl-photo/commit/546b82d586fbda8684e08b4e6f95601cd0e23674) | 2026-10-23 |
| v2.18.0_beta1 | [`34882ab`](https://github.com/rsilvabr/jxl-photo/commit/34882abea1e6b8078c283004fb66e9e25a49baa7) | 2026-10-29 |
| v2.22.0_beta1 | [`f7cbcba`](https://github.com/rsilvabr/jxl-photo/commit/f7cbcbaf66ae2913b5fb4522cacc8a27fc899b69) | 2026-11-04 |
| v2.24.0_beta1 | [`da21da8`](https://github.com/rsilvabr/jxl-photo/commit/da21da8ff5d82caca8d29c0239ec0387a907cf74) | 2026-11-06 |
| v2.29.0_beta1 | [`f31f5ca`](https://github.com/rsilvabr/jxl-photo/commit/f31f5caa18ab1425c4e5f95a065b54f3b9482caa) | 2026-11-12 |
| v2.30.0_beta1 | [`f7ee16b`](https://github.com/rsilvabr/jxl-photo/commit/f7ee16bec6b6ebdbe007e38fe5ae8c570d5998ad) | 2026-11-13 |
| v2.30.1-rc1 | [`e613564`](https://github.com/rsilvabr/jxl-photo/commit/e61356432e664a412b8bce145d87fab01a10c7ee) | 2026-11-13 |
| v2.30.1-rc2 | [`899f7bc`](https://github.com/rsilvabr/jxl-photo/commit/899f7bc4bc07e75f47fb733b1ca6dec218fc04b4) | 2026-11-14 |
| v2.30.2-rc1 | [`85a357c`](https://github.com/rsilvabr/jxl-photo/commit/85a357cfac958eaa5031d73294a26f65f45e428d) | 2026-11-14 |
| v2.30.2-rc2 | [`dacc939`](https://github.com/rsilvabr/jxl-photo/commit/dacc939786148f97faf23b0dc43e135f423127cf) | 2026-11-14 |
| v2.31.0-rc1 | [`0f7b30a`](https://github.com/rsilvabr/jxl-photo/commit/0f7b30a9113a3b3d0ccd4da0419942af2be236e5) | 2026-11-20 |
| v2.31.0-rc3 | [`43eebde`](https://github.com/rsilvabr/jxl-photo/commit/43eebdec952a718d136ff4847a13bd3a5e09efb7) | 2026-11-22 |
| v2.31.0-rc4 | [`fbbfae2`](https://github.com/rsilvabr/jxl-photo/commit/fbbfae2a2320c40c03d75017072ec6d959b3ff90) | 2026-11-22 |
| v2.31.0-rc5 | [`f23f2e7`](https://github.com/rsilvabr/jxl-photo/commit/f23f2e7d7ed6b490ebed333d76d6c3c6bc351b3d) | 2026-11-22 |
| v2.31.0-rc6 | [`aac57f1`](https://github.com/rsilvabr/jxl-photo/commit/aac57f138a4323d8e7dc5aa4e6f19bf17e05d9c8) | 2026-11-22 |
| v2.31.0-rc7 | [`9fa90a4`](https://github.com/rsilvabr/jxl-photo/commit/9fa90a46ac95c4df40a354d1979fa881a32ce6d7) | 2026-11-23 |
| v2.31.1-rc1 | [`6bc2695`](https://github.com/rsilvabr/jxl-photo/commit/6bc26951177196f034a106f475fecbd0fd7fba20) | 2026-12-08 |

---

## v3.0.0-beta2

**A test version**, after v3.0.0-beta1. Every file it writes records `3.0.0-beta2` in its
`xmpMM:History`. Masters, copies and packed JPEGs are made as before; what an existing
command line does differently is in
[upgrading](../upgrading.md#v300-beta2-from-v300-beta1-or-v2313-more-is-asked-before-a-jxl-is-written-over).

**The window:**

- *Japanese*, beside English and Portuguese. It begins in the language of Windows;
  *Settings*, *Appearance* changes it. The menu, the logs and most of these pages are in English.
- *Two new pages* help to decide before anything is converted, each also in Portuguese and
  Japanese: [two choices before you convert](../two_choices.md) and
  [every distance, with photos](../distances.md).
- *Compare*, **Several** (V): one place of the photo in several files side by side: the
  original, JXLs at several distances, and JPEGs at quality 100, 95 or 90. It begins with up
  to nine pictures. One at a time, a round without the names, and the view saved as one PNG.
  *+2 stops* can be +4 or +6, and *Show me a hard place* goes to a dark place with fine
  detail. The list shows about how large each distance becomes before it is made, and the
  distances are worked out several at once.
- *A master* goes up to distance 0.3 now, and the step *Near master* is 0.3 in place of 0.2;
  above that the window says copies. *Free up space* and `MASTER_MAX_DISTANCE` stay at 0.1.
- *Convert*, *More options*: a sharpening of one's own, JPEG copies of turned photos
  upright, TIFFs that come back without the small preview, another name for the export
  folders. What was set in the menu and changes the files is said before a run. A drive that
  goes away ends the run, which names it, and no photo counts as failed for it. After a
  shortage of memory it takes more photos at a time again.
- *Sync*, **an event with a new name:** where the JXLs lie in folders of their own, each photo
  used to be made again. Now the photos are compared by their bytes, and after a yes the JXL
  folders get the new name too ([how](../window_sync.md#when-a-folder-gets-another-name)).
  *Write down the new name* does what menu 5 does, from Sync, Convert and *Free up space*.
- *Sync*, **JPEGs exported again:** *Make these again…* packs them anew after a yes, for this
  one time; the older JXLs go whole into `jxl-photo set aside`. Only for routines made in the
  window.
- *Sync* **opens for a folder from a command line:** `jxl-photo.exe "E:\Photos\Travel" --page=sync`
  shows the routine that looks after that folder, or the page for a new one filled in with it.
  Nothing is looked at or run by it. A shortcut or another program can open it so
  ([Sync](../window_sync.md)).
- *Care of the archive* (*Settings*) looks at every JXL of a folder: whether a packed JPEG
  still comes back, whether a picture is what was noted when it was made, whether camera data
  and small pictures are where IrfanView and Explorer look. What can be mended is offered with
  a tick each, and nothing is compressed again
  ([more](../window.md#before-you-trust-it-with-an-archive)).
- *Small pictures of JXLs in Explorer* (*Settings*, *Programs*): the Windows program brings
  [jxl-thumb 0.2.5](https://github.com/rsilvabr/jxl-thumb/releases/tag/v0.2.5) in place of 0.2.3.
  Each small picture now has a limit of memory and of time, and lossless SilverFast scans that
  looked too dark there have their right brightness. Where they are on already, press
  *Use the newer version*.

**The scripts:**

- **A JXL that can be a photo's only copy is written over only with a proof.** Likeness was
  enough before, and scans with the same film edge are alike. A JXL made by a run that
  deletes its original remembers that (`jxlphoto-only:1`), so a plain `--sync` asks too
  ([what proves it](../behavior_and_limitations.md#what-proves-that-an-output-is-this-photos)).
- **The notes of *Free up space* are asked by the photo's bytes too,** not only by the place
  it left, so they hold after its folder was renamed
  ([known issues](../known_issues.md#after-free-up-space-and-a-new-name-for-the-folder-an-edited-photo-could-replace-the-originals-jxl--v300-beta1)).
- **A photo that would be skipped, while the file there may be another photo's,** is named,
  exit code 1: one file of each such folder is compared, 12 folders in a run at most
  ([how](../behavior_and_limitations.md#whose-file-is-that-before-a-photo-is-skipped)).
- **`--provenance adopt`** asks for the same proof, its grain included, and a mark it put on a
  JXL deletes nothing by itself.
- **A TIFF that came back from a JXL** does not replace it, now also for turned photos, for
  JXLs of other programs and after menu 6
  ([known issues](../known_issues.md#a-jxl-of-another-program-encoded-again-from-the-tiff-that-came-back-from-it--up-to-v300-beta1)).
- **Menu 6 is for JXLs of any program:** it puts their camera data where IrfanView reads it,
  with or without small pictures (`--explorer-thumbnail keep`). A small picture no longer
  hides them. Nothing is compressed again.
- **`--new-export replace`** puts an older JXL back that a cut run left aside when its JPEG is
  gone, and stops where ten or more, and over half, would be replaced at once
  (`--new-export-yes N` says yes). It takes a JPEG that only carries the mark of
  photo-origin-tag for the user's own.
- **The TIFF comes back** from another program's lossy JXL in a wide colour space, where the
  decoder ended with "ICC profile changed". A JXL of v2.18 or older whose profile stands alone
  in `CreatorTool` is exported to JPEG and PNG again.
- **`tools/get_tiffs_back.py`**, a small program that makes the TIFFs from the masters
  without JXL Photo ([more](../without_jxl_photo.md)). A sync knows its
  TIFFs of one page and keeps their masters.
- **What tiff-workflow keeps is no photo:** folders `OLD_TIFFs`, `OLD_TIFF` and `OLD_PADDED`,
  and files it did not finish, get no JXLs and no copies any more, in the window too
  ([the rule](../modes.md#folders-and-files-of-tiff-workflow)). The log, the menu's Auto Mode and
  the window say how many files are passed over.
- **Modes 6 and 7 go through no link** (junctions, symbolic links, a disk mounted in a folder): a
  run takes what it would take in the same library without its links, and names each link. It ends
  with exit code 1 while photos stay out behind a link that leads out of the input folder, or whose
  place can't be read, and while their results would lie behind a link. To convert what lies behind
  a link, give the link itself as the folder of a run of its own. An export folder whose folder of
  results is a link can't be converted in these two modes. `--link leave` and `--links FILE` say
  that a link is to be left out; the menu and the window do not ask. Before, a link inside an
  export folder brought another event's originals in, and a run that deletes took them; a link
  beside the events that leads into an export folder hid photos
  ([known issues](../known_issues.md#modes-6-and-7-took-the-photos-behind-a-link-that-leads-out-of-the-export-folder--up-to-v300-beta1),
  [the rule](../modes.md#modes-6-and-7)). Auto Mode's list, the number of photos the menu says before a
  run, *Convert*, *Sync* and *Lists* go by the same search. Right before a source goes or a result
  lands the scripts ask Windows once more. The other modes are as they were.
- **A refused file no longer gets advice that was followed already:** under `--provenance content`
  the lines after a refusal still said to run again with that option, or with `--restamp-moved`.
  They say now to move the existing output to another folder. What is refused is the same.
- **A master whose record is written anew** after its folder was renamed also notes the bytes
  it had before (`jxlphoto-was:`), so what was made from it until then still knows it
  ([the note](../metadata_written.md)).

**Verification.** With libjxl 0.13.0: 11,287 tests of the scripts pass (12 skipped), and
4,912 of the window and of its steps (101 skipped). Two more of the window failed in that run:
one passes by itself, and the other, whose own test picture was wrong, is mended. The tests of
the built program pass. Modes 6 and 7 were run by it, and by the scripts, on a library with
junctions. The real-photo battery passes all 220 checks (219 of them run by the built program),
and photo-backup's contract test passes with the scripts (36). Not tried yet:
Windows 10, a NAS or another network drive, Windows on Arm; modes 6 and 7 with a symbolic link
(the tests use junctions); the window's new questions on a real library of thousands of photos.

---

## v3.0.0-beta1

**A test version**, the first after v2.31.3 and the first with a window. Every file it
writes records `3.0.0-beta1` in its `xmpMM:History`. Without the new options, a command
line, a preset or a folder list of v2.31.3 makes the same files, but for the rare cases
below.

**The window** (`jxl-photo.exe`, in English and Portuguese; [its guide](../window.md)).
It runs the same scripts. Converting, comparing and syncing only read the originals;
one tab, *Free up space*, can take them out of the library.

- *Photos*: a folder or single photos, up to 20,000, with what each file is: film scans,
  how a JXL is stored and at which distance, the colour profiles. JXLs from v2.31.1 on
  name their distance only when their integrity record confirms it.
- *Compare*: the real result over the original, held, split or as a difference; the
  worst places by Butteraugli, the verdict by SSIMULACRA 2; a blind test; both sides
  brightened from the 16-bit pixels; twelve photos of a folder at once. The kind of photo
  and what is recommended for it stand at the top.
- *Convert*: masters, sRGB copies, smaller copies, lighter JXLs, JPEGs packed whole, and
  the TIFF or the JPEG back. New files go into a new folder beside the photos or by the
  modes 0 to 8, as the scripts' own planning answers. Nothing is replaced in any mode.
  Copies and TIFFs made from other photos of the folder are left out unless asked for.
  Under *More options*: a distance for film scans, a copy of the original beside a JXL that
  could not keep everything, copies in Adobe RGB or a profile out of a file, the depth and
  compression of a TIFF that comes back, and the command that does the same. Copies also
  as PNG, with 8 or 16 bits.
- *A run that was cut* is finished by the next one: a missing page of a scan, a packed
  JPEG that was not checked yet, temporary files that stayed.
- *Of a TIFF and a JPEG of one name* the TIFF is made and the JPEG named. A JXL that does
  not say it was made from this photo is never taken for its result.
- *How much of the computer to use*: Light, Normal, Maximum, or a number of photos and a
  priority of Windows; changed while a run goes on. At a lower priority one step of a
  photo may take an hour instead of 15 minutes. *Stop now* ends a program that hangs.
- *Sync*: a routine for one folder made in the window; the presets of the menu; a quick
  look by dates and a complete one; folders and events switched off and on. A run starts
  only after a complete look with the same settings. A routine never replaces a JXL that
  does not say it was made here. The order of the steps and of the lines of a list can be
  changed, and all steps can go folder by folder; what needs something else stays behind it.
  With photo-origin-tag (0.9.0 or newer), which does not come with the program, Sync can
  write into TIFFs and JPEGs what they were made from, after a yes each time and before
  their JXLs are made; what has its JXL already, or may have one, stays as it is.
- *Lists*: folder lists of up to 2,000 folders, each with its own mode or a new folder
  beside, checked and written by the wizard's own code. A list made by a person is changed
  after a yes, with a dated copy beside it, and only in the lines that were changed.
- *Free up space*: TIFFs with a master up to 0.1 and JPEGs packed without loss are compared
  with their JXL and moved into `jxl-photo set aside` on the same drive, put back, or, after
  seven days or once photo-backup has the JXL on another disk, deleted for good, by the
  number a person types.
- *History*: the last 200 runs, and the photos that need a look, with reason and log.
  *Do it again* opens the photos and the choices of a past conversion.
- *Settings*: the working folder, performance, which libjxl, ExifTool and ImageMagick
  run (the choice of `jxl_photo.py setup`), small pictures of JXLs in Explorer, and news
  of a version, asked of GitHub once a week.

**The Windows program** is built from this repository, with two programs in one folder:
`jxl-photo.exe` is the window and still answers every command of 2.x (`--run-preset`,
`encode`, ...); `jxl-photo-cui.exe` is the menu
([upgrading](../upgrading.md#v300-beta1-the-windows-program-from-jxl-photo-exe)).

**The scripts, against v2.31.3:**

- **`--keep-folders`:** mode 2 with an output folder writes the same subfolders there, in
  all four scripts, as the `KeepFolders` column of a folder list and among all options of
  the wizard. The output folder lies outside the input, and the option is refused with a
  delete and in other modes (exit 2). An older version refuses a preset or a list that
  uses it ([keeping the subfolders](../modes.md#keeping-the-subfolders-in-mode-2)).
- **A dry run says how many existing outputs would be replaced**, in the text, as
  `overwritten` in `--summary-json` and in the wizard's summary, which were 0 before. The
  decoder's dry run no longer counts a TIFF it would refuse as `ok`; the transcoder's
  automatic mode ends its dry run with exit code 0 also when a file would be refused, as
  the other routes do.
- **A preset of one folder** run with `--run-preset` ends with the same table and combined
  log as a folder list.
- **A folder `jxl-photo set aside`** with its journal `jxlphoto_set_aside.jsonl` holds
  originals taken out of a library on purpose. No search takes them for photos, and no run
  writes there. One named by hand is taken, but never by a run that deletes or replaces it.
- **The wizard's settings file**, presets included, is on the disk before it takes the
  old one's place.
- **A photo whose XMP names a property twice** with one value (Canon's Digital Photo
  Professional writes such ones) gets its smaller JXL; two different values, or a
  structure that is there twice, are an error that says so (#1145).
- **An EXIF orientation of 0** no longer stops the encoder or the way back to a TIFF. It is
  carried as it is (#1146).
- **A new scan under the name of an original that was set aside or deleted for good** is
  never written over its JXL, which can be the only copy, nor called up to date: their
  bytes or their pictures must be the same, in every run; else both stay (exit 1). So
  does an undated photo that was only made brighter since: give it another name.
- **A TIFF or a JPEG brought back beside its JXL** does not replace it, or itself, in the
  next run, as long as it is what was written; a TIFF you changed is encoded as before.
- **A JPEG exported again** can replace its JXL with `--new-export replace`, when capture
  time and scene say it is the same photo
  ([the rule](../behavior_and_limitations.md#a-jpeg-exported-again)). Without the option it is
  refused, as before.
- **Safer or stricter:** `--delete-skipped` over a master made without loss asks for
  identical pixels in every run; the setting `EXCLUDE_FOLDERS` holds; one folder written in
  two ways is known in a folder list; a work folder that refuses writes ends the run at once
  ([upgrading](../upgrading.md#v300-beta1-from-v2313-a-preset-that-keeps-the-subfolders-needs-this-version)).
- **Folder lists:** one with more than some 4,000 lines is checked in half a minute, where
  the check came to no end; one whose first line is empty is read.
- **A 16-bit photo above some 178 megapixels** is converted, a stitched panorama or a
  large scan. Every version before stopped at it with "Getting pixel data failed", and
  its TIFF stayed ([known issues](../known_issues.md#a-16-bit-photo-above-some-178-megapixels-is-not-converted--all-versions-up-to-v2313-1147), #1147).

**Verification.** With libjxl 0.13.0: 10,269 tests of the scripts pass (13 skipped) and
some 4,000 of the window, of its steps and of the built program; the real-photo battery
passes all 220 checks, in folders named with Japanese characters, `[ ]`, a space and `%`;
photo-backup's contract test passes (36). Not tried yet: Windows 10, a NAS or another
network drive, Windows on Arm.

---

## v2.31.3

**Released 2026-12-23**, the stable release after [v2.31.2](#v2312). It holds
the six development versions since v2.31.2, [dev1](#v2313-dev1) to
[dev6](#v2313-dev6), whose technical notes follow, and the last fixes after
them (#1143, #1144). A command line, a preset or a manifest of v2.31.2 makes
the same files, except in the cases below.

**A smaller copy never replaces its master** (#1111, #1113, #1123). A TIFF
decoded from a JXL with less than it holds (`--depth 8`, `--none`, `--basic` or
`--matrix` with another profile, a maker note that did not fit), or a resized or
converted JPEG or PNG, left where the original was, was encoded over that JXL
by the next run, exit 0. It is refused now, whatever the flags, in a dry run
too: exit 1, both files stay, the others are converted. A `--none` TIFF carries
one mark that says so (#1112). A full decode that was retouched and a new
export at any depth go through as before.
[What is refused, what goes through](../behavior_and_limitations.md#a-copy-made-from-a-jxl-never-replaces-it).

**Another photo under the name of an existing output is refused** (#1128,
#1129, #1139), where the name and the date decided and it was "up to date" or
written over the older photo's output: rolls that start again at 0001, a second
camera, a counter past 9999. The capture times are compared, and where they
differ and the run would write, the pictures: a corrected clock goes through,
another scene is refused. In a run that deletes, a file or an output without a
time is compared by its picture (#1130): refused, or written over and named
with `--undated-other-scene replace`. Two photos with the same time under one
name are still taken for one.
[The rule and its limits](../behavior_and_limitations.md#another-photo-of-the-same-name).

**Which programs run is a choice** of jxl-photo's own: `jxl_photo.py setup`
keeps several versions of libjxl, ExifTool and ImageMagick, before the PATH and
for jxl-photo alone, with libjxl 0.11.2 for masters only. It takes a link, an
archive or a folder when a download fails, prepares everything that is missing
with one question, opens in the Windows program (`jxl-photo.exe setup`) and
speaks JSON to other programs. A choice that cannot be obeyed stops the run
before anything is written. Without a choice every run is as before.
[Which programs jxl-photo runs](../install.md#which-programs-jxl-photo-runs).

**The check of a lossy page asks for its worst part** (#1131), 64 x 64 pixels,
up to distance 0.25: an average hid a grey strip. Above distance 1 the
transcoder's floor is 18 dB, so grainy scans go through (#1132).

**Scans and maker notes.** SilverFast's note in a scan that names a camera is
carried byte for byte and comes back without a flag (#1118, #1119); a camera's
note on the first page beside an EXIF on a later one decodes again, from the
JXLs of v2.31.1 and v2.31.2 too (#1133); a TIFF whose note ExifTool cannot read
is kept (#1134).

**During a run.** A JPEG or PNG saved again while it is encoded is that file's
error (#1114), a TIFF saved again is never deleted by that run (#1116), and a
file rewritten in place is on the disk before it replaces the original (#1115).

**With libjxl 0.11 on the PATH**, a smaller copy of a turned photo lay on its
side (#1140), and a copy of a scan gave a TIFF with wrong colours (#1144). The
first is that file's error now, and so is a lossy JXL that holds its profile
whole; the copy of a lossless scan is right.

**Rare cases closed.** Rows of picture a TIFF's header hides keep the TIFF
(#1135); a PNG whose `sBIT` is not true is refused in a lossless conversion
(#1136); a colour test that could not run is that file's error only (#1137); a
Motion Photo with more than 4.26 MB after its picture is listed as not supported
(#1125); `setup` never installs a Python (#1124), nor hangs in a folder that
refuses writes (#1143).

34 bugs, #1111–#1144 (rounds 128 to 131,
[bug tracker](bug_tracking_since_v1.0.md)). What an existing command line does
differently:
[upgrading](../upgrading.md#v2313-from-v2312-a-copy-made-from-a-jxl-is-refused-in-its-place-and-so-is-another-photo-of-the-same-name).
Files earlier versions wrote: a master may have been replaced by a smaller copy
of itself ([how to find them](../known_issues.md#a-master-replaced-by-a-smaller-copy-made-from-it--before-v2313-1111-1113)),
or a photo's JXL by a second photo of the same name
([known issues](../known_issues.md#a-second-photo-of-the-same-name-replaced-the-first-ones-jxl--all-versions-up-to-v2312-1128-1129)).

**Verification.** With libjxl 0.13.0: 8279 tests pass (9 skipped); the
real-photo battery passes all 220 checks, in folders named with Japanese
characters, `[ ]`, a space and `%`; photo-backup's contract test passes (36).
v2.31.2 and the last development version ran side by side, with nothing chosen
in the setup, through five steps of everyday work (masters, JPEGs, sRGB and
phone copies) over one made library, 11 rounds: the same exit codes, the same
files. What concerns libjxl 0.11 was tried with the real 0.11.2: six colour
profiles, a scanner's among them, as lossless and as lossy JXLs. Every round was
checked by an independent review.

### Development builds

Tagged in git only, never published (no GitHub release, no exe). Each one's
notes are in its own section below.

| Tag | Commit | Date | What |
|---|---|---|---|
| [v2.31.3-dev1](#v2313-dev1) | [`a832467`](https://github.com/rsilvabr/jxl-photo/commit/a8324671e22e97001517c6248b9982bb2edad5d9) | 2026-12-22 | a smaller copy never replaces its master, photos saved during a run (round 128) |
| [v2.31.3-dev2](#v2313-dev2) | [`5c18aae`](https://github.com/rsilvabr/jxl-photo/commit/5c18aae54a9e248d0d118b50dbbda6e4cf1530ac) | 2026-12-22 | a `--depth 8` decode saved again at 16 bits is refused too; the refusal's words |
| [v2.31.3-dev3](#v2313-dev3) | [`60d41e7`](https://github.com/rsilvabr/jxl-photo/commit/60d41e74d60e8648d15384a2393be5e3f199c579) | 2026-12-22 | SilverFast's maker note carried as bytes, and seven neighbours (round 129) |
| [v2.31.3-dev4](#v2313-dev4) | [`5011065`](https://github.com/rsilvabr/jxl-photo/commit/501106521f1ad6f94be60ca8abb90a60f33a41a9) | 2026-12-23 | another photo under a used name; the worst part of a picture (round 130) |
| [v2.31.3-dev5](#v2313-dev5) | [`d1e45eb`](https://github.com/rsilvabr/jxl-photo/commit/d1e45ebd65ad6c6c37204854bdad9a4bc3d8932c) | 2026-12-23 | the toolkit's own exports beside their masters; `--undated-other-scene` |
| [v2.31.3-dev6](#v2313-dev6) | [`b89ec08`](https://github.com/rsilvabr/jxl-photo/commit/b89ec081b19946b1f522a1ac1eeb9a6211b0d04d) | 2026-12-23 | which programs run; no copy on its side with libjxl 0.11 (round 131) |

## v2.31.3-dev6

**Not published: a development version** (2026-12-23), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.3-dev6` in
its `xmpMM:History`. Without a choice in the setup every run is as in dev5.

- **Which programs run** is a choice of jxl-photo's own, kept by
  `jxl_photo.py setup` in `.jxl_photo_programs.json` and read before the PATH by
  the four scripts, `--serve`, the wizard and the Windows program
  ([how](../install.md#which-programs-jxl-photo-runs)). libjxl has two places,
  masters (from 0.11.2 on) and everything else (from 0.12 on). A choice that is
  gone, broken or another version stops the run, exit 2, before anything is
  written. The log names the copy that ran.
- **The setup** keeps a list of versions: add, choose, back to "as it comes",
  on and off the PATH, out of the list. When a download fails it takes another
  link, an archive or a folder; `[e]` prepares everything that is missing with one
  question; a missing Visual C++ is named. It opens in the Windows program too.
- **`setup --json`** is the same for another program.
- The wizard's distances have a line for 0.01 when the masters' libjxl is 0.11.
- **With libjxl 0.11 a smaller copy of a turned photo** is that file's error; it
  lay on its side (#1140).
- What the re-check of dev5 found (#1142): `replace` names every page it writes
  over; a decode to JPEG or to an 8-bit PNG is not asked; the pages say what to do
  with scans dated by a program that keeps the file's date.
- The Windows program is told of a new release when its own program is out;
  versions named `-beta1` are understood, and never offered.

---

## v2.31.3-dev5

**Not published: a development version** (2026-12-23), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.3-dev5` in
its `xmpMM:History`. What the check of v2.31.3-dev4 found, and one choice.

- **Undated photos are a choice** (#1130):
  `--undated-other-scene {refuse,replace}`, `UNDATED_OTHER_SCENE` in the four
  scripts, "Undated photos" in the wizard's review. Refuse is the default;
  replace writes over the older photo's output and names each one. Also asked
  now when only one of the two files names a capture time.
- **A JPEG, PNG or TIFF this toolkit made** may lie beside its master again:
  dev4 called it another photo (#1138).
- **A 16-bit PNG made in a run that deletes its JXL** is not written over by
  another photo of the same name (#1139).
- The documentation says what else counts as another picture (turned, mirrored,
  scanned again), and what to do with a renumbered series and corrected times.

---

## v2.31.3-dev4

**Not published: a development version** (2026-12-23), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.3-dev4` in
its `xmpMM:History`.

- **Another photo under the name of an existing output** is neither "up to
  date" nor written over (#1128 in the encoder, #1129 in the others). Rolls
  that start again at 0001, a second camera body, a counter past 9999: the
  name and the date decided, and after a run that deletes the JXL written over
  was the older photo's only copy. Now the capture times of both files are
  compared, and where they differ and the run would write, the pictures: a
  corrected clock goes through, another scene is refused, exit 1, both files
  kept. A JXL made from `foto.jpg` is not `foto.tif`'s. In a run that deletes,
  scans without a time are compared by their picture (#1130).
- Up-to-date JXLs that record another folder are counted in one line;
  `--restamp-moved` settles them. Refused photos are counted under a name of
  their own in the summary.
- **The pixel check of a lossy page** asks for the worst part of 64 x 64
  pixels too, up to distance 0.25 (#1131): a grey strip or a corner from
  another place hid in the average. The transcoder's floor above distance 1 is
  18 dB (#1132): real grainy scans were "not this picture".
- **A camera's maker note on page 0 and an EXIF of its own on a later page**
  decode again, also from the JXLs of v2.31.1 and v2.31.2 (#1133). A TIFF whose
  maker note ExifTool cannot read is kept, and its JXL says so (#1134).
- Rare: rows of picture a TIFF's header hides keep the TIFF (#1135); a PNG
  whose `sBIT` is not true is refused in a lossless conversion (#1136); a colour
  test that could not run is that file's error, no longer the label of every
  later file (#1137).
- The decoder waits up to two seconds for its own new TIFF while another
  program holds it (#1126); a restamp and the adopt stamp work on a JXL whose
  EXIF is compressed (#1127).
- Two inputs for one output: the message no longer advises to split the run.
  25 sentences of the documentation corrected or added.

## v2.31.3-dev3

**Not published: a development version** (2026-12-22), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.3-dev3` in
its `xmpMM:History`.

- SilverFast's maker note (`LSI1`, 130 bytes of scan settings) and a maker
  note that is plain text hold no offset, so they are carried as bytes: the
  encoder puts them into the EXIF block itself (#1118), the decoder into the
  TIFF after ExifTool's last write (#1119). In a scan that names a camera
  (Canon, Nikon, Minolta, Sigma...) ExifTool took the note for that camera's: it was
  left out of the JXL or failed the decode. Every other maker note goes the
  way it went.
- The decoder: a tag it says it cannot carry into the TIFF (a later page's
  maker note whose offsets cannot follow it) no longer makes the whole group
  an error; the JXL is kept, as documented (#1120).
- The encoder: a maker note left out is marked in the JXL (#1121).
- `--restamp-moved` and the adopt stamp leave a master's EXIF byte for byte as
  it is, compared before the master is replaced; with a maker note ExifTool
  cannot read they failed (#1122).
- The recompressor refuses a JXL that is a smaller copy of the master it
  would replace (8 bits of a 16-bit picture, or without its profile) (#1123).
- `jxl_photo.py setup`: its question to `py` never makes Python's install
  manager install a Python (#1124).
- The transcoder: a JPEG with more than 4,260,096 bytes after its picture (a
  Motion Photo with a long video) is listed as not supported, so
  `--on-imperfect complete` sends its original, and the lossy route no longer
  advises a lossless one that cannot work (#1125). The guides say the limit.

## v2.31.3-dev2

**Not published: a development version** (2026-12-22), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.3-dev2` in
its `xmpMM:History`. The points of dev1's check.

- The TIFF encoder: a `--depth 8` decode saved again as a 16-bit TIFF by a
  program that keeps its XMP is refused over its master like the 8-bit one:
  its mark decides where the TIFF names that JXL and the JXL records more than
  8 bits (#1111). In a folder of its own, or renamed, it goes through with its
  own JXL as before.
- The words of that refusal: "each TIFF holds less than the JXL it would
  replace", and what the JXL has that the TIFF lacks. "The same picture" is
  said only of identical pixels; one that is nearly the same can be a small
  retouch, and the way to archive it is named. A TIFF of a kind the encoder
  does not convert (IrfanView saves a grey scan in palette colour) gets the
  error that says so, as in v2.31.2.
- known_issues.md: the commands that find replaced masters for PowerShell too.
- The test of a live writer's lock (`checksums.md5`) no longer depends on how
  long a process takes to start.

## v2.31.3-dev1

**Not published: a development version** (2026-12-22), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.3-dev1` in
its `xmpMM:History`. Fixes only, from the review of the whole v2.31.2 set.

- The TIFF encoder: a TIFF decoded from a JXL that holds less than it
  (`--depth 8`, `--none`, `--basic` or `--matrix` with another profile, a
  maker note that did not fit) and left beside it was encoded over it by the
  next run, and the smaller copy became the only one. It is refused now, in
  every mode, with `--overwrite`, `--no-overwrite-guard` and a delete too, and
  in a dry run: exit 1, both files stay, the other files are converted
  (#1111). Recognised by its marks and bits, and, for one a `--none` decode of
  an older version wrote (no mark), by its picture. A full decode retouched, a
  new export and a TIFF worked on in a folder of its own go through as before.
- `--restamp-moved` no longer advises to delete a JXL by hand; a TIFF that was
  decoded from a JXL is named apart, and that JXL is the master (#1117).
- A `--none` TIFF carries one mark in its XMP: that it is a reduced copy, and
  of which JXL (#1112).
- The transcoder: the rule of #804 (an export never comes back over the JXL
  it was made from) holds in every case: a resized or converted export, auto
  mode, a run that deletes in a mode that collapses folders, a renamed folder
  with the guard off (#1113).
- The transcoder: a JPEG or PNG saved again while it is encoded is an error of
  that file, run again; its old version was archived and then read as up to
  date (#1114).
- A file rewritten in place (the recompressor, the thumbnail refresh, the
  restamp, `--repair-jbrd`) is flushed to the disk before it replaces the
  original; when it cannot be, the original stays (#1115).
- The encoder: a TIFF saved again between the page analysis and its
  conversion is never deleted by that run, and the message names the cause
  (#1116).

## v2.31.2

**Released 2026-12-20**, the stable release after [v2.31.1](#v2311). It holds
the eight development versions since v2.31.1 — [dev1](#v2312-dev1) to
[dev8](#v2312-dev8), whose technical notes follow — and its code is dev8's,
with the version number and the address `setup` downloads ExifTool from
(#1110). A command line, a preset or a manifest of
v2.31.1 makes the same files: the same pixels and metadata, the same exit
codes, the same sources deleted and kept. What is new is said, or done only
when asked for. Against v2.31.1:

**Every photo that did not become a perfect JXL is named** (dev2). A source
whose output is not a perfect copy (part of the picture or of the metadata
left out, an error, a damaged or unsupported file, a source kept by a safety
rule or a policy) is named with its class and its reason: in a block
`Not a perfect JXL (N):` at the end of the run, in the `not_perfect` key of
`--summary-json` and of a `--serve` answer, in the wizard's summary, and in
`jxlphoto_not_perfect.txt` in the destination folder. A JXL that leaves part
of its source out carries a mark (`jxlphoto-leftout:`), so a later `--sync`
lists it again. Nothing is deleted that was not before.
[The list](../guide_delete_safely.md#the-list-of-imperfect-outputs).

**The complete destination, when asked** (dev3–dev5). `--on-imperfect
complete` or `all` (the setting `ON_IMPERFECT`; the wizard's *Imperfect
photos* row), in the encoder and in the transcoder's JPEG/PNG → JXL, copies
the original of such a photo into its JXL's folder under its own name: read
back, compared and recorded in `jxlphoto_sent_originals.txt`. The source
stays where it is, also in a run that deletes. A later run leaves the copy
out of its sources, and removes it once the photo has a perfect JXL. The
default stays `list`, and sending needs the overwrite guard on.
[The complete destination](../guide_complete_destination.md).

**Or moved, when asked** (dev6–dev8). `--move-originals` (the TIFF encoder,
with `--delete-source`; the row's `[m]` in the wizard) copies the original,
checks the pixels of the photo's JXL, compares the copy with the photo byte
for byte while it holds both, and only then deletes the source. Any doubt
keeps the source, and says why (`ORIGINAL COPIED, SOURCE KEPT`).

**The transcoder checks the pixels of every lossy JXL it writes** (dev2),
with or without a delete: one below its PSNR floor is an error (exit 1), set
aside as `<name>_jxlphoto-error.jxl` and converted again by the next run.

**Clearer refusals** (dev1, dev5). `--strip` with `--delete-source` is
refused (exit 2): such a JXL holds none of the TIFF's metadata.
`--run-preset` exits 2 when it refuses a preset before anything starts (it
was 1, the code of a run that finished with errors).

**Edge cases closed** (dev1, dev2, dev4). A TIFF with two things a JXL cannot
hold (Photoshop layers and DNG private data) converts again and keeps its
TIFF; v2.31.1 made it an error with no JXL. The encode record names the
distance cjxl really encoded at: with libjxl 0.12 or newer a lossy distance
below 0.05 is encoded at 0.05, and now recorded so; the floor is known only
for the libjxl versions measured (#1018). A TIFF put by hand beside its JXL,
byte for byte the photo the run converts, is left out instead of stopping
the run with "Duplicate output destination".

97 bugs fixed, #1014–#1110 (rounds 125–127, M1, M2, dev8 and the setup's,
[bug tracker](bug_tracking_since_v1.0.md)), most of them in the new options
before they were published. What an existing command line does differently:
[upgrading](../upgrading.md#v2312-from-v2311-what-an-existing-command-line-does-differently).
Files earlier versions wrote: only the encode record of a lossy JXL written
below distance 0.05 with libjxl 0.12 or newer names a distance its pixels do
not have; the toolkit reads it right, nothing to do
([known issues](../known_issues.md)).

**Verification.** With libjxl 0.13.0: 7347 tests pass (11 skipped); the
real-photo battery passes all 217 checks, in folders named with Japanese
characters, `[ ]`, a space and `%`; photo-backup's contract test passes (36,
JP-1 to JP-26).
v2.31.1 and v2.31.2 were run side by side on the same copies of real photos
(27 scenarios): the same exit codes, codestreams and pixels at every step;
what differs is this release's own (the version, the `not_perfect` keys of
`--summary-json`, the new options in the usage text,
`jxlphoto_not_perfect.txt`). The owner's own presets, run by v2.31.1 and
then by v2.31.2 over one library, redid no JXL and changed or removed no
file. Every round was checked by an independent review, and every fix has a
test that fails without it.

### Development builds

Tagged in git only, never published (no GitHub release, no exe). Each one's
notes are in its own section below.

| Tag | Commit | Date | What |
|---|---|---|---|
| [v2.31.2-dev1](#v2312-dev1) | [`c2053d9`](https://github.com/rsilvabr/jxl-photo/commit/c2053d91633e291f2bab953370f8347439fb7c8f) | 2026-12-18 | `--strip` with a delete refused; the encode record names the distance cjxl encoded at (round 125) |
| [v2.31.2-dev2](#v2312-dev2) | [`3788fc3`](https://github.com/rsilvabr/jxl-photo/commit/3788fc374285dfaa835165ad20249bc0934598df) | 2026-12-18 | every photo that did not become a perfect JXL is named; the transcoder checks the pixels of every lossy JXL (round 126) |
| [v2.31.2-dev3](#v2312-dev3) | [`347b37a`](https://github.com/rsilvabr/jxl-photo/commit/347b37a573ad4d259e75f36586656a80a1cf838b) | 2026-12-19 | `--on-imperfect complete\|all`: the original of an imperfect photo copied beside its JXL (round 127) |
| [v2.31.2-dev4](#v2312-dev4) | [`de59925`](https://github.com/rsilvabr/jxl-photo/commit/de599250976f87f709017810707a24b7d1c3da9f) | 2026-12-19 | a recorded copy is never a photo of a run (round 127R) |
| [v2.31.2-dev5](#v2312-dev5) | [`b244a77`](https://github.com/rsilvabr/jxl-photo/commit/b244a7727c5560f2494a3c8119650abb9f2882a6) | 2026-12-19 | the minors of round 127R's check; `--run-preset` exits 2 for a preset it refuses |
| [v2.31.2-dev6](#v2312-dev6) | [`60460c8`](https://github.com/rsilvabr/jxl-photo/commit/60460c8060310c97798840b06812ec62fb757a3a) | 2026-12-19 | `--move-originals`: copied, compared, then the source deleted (round M1) |
| [v2.31.2-dev7](#v2312-dev7) | [`becbba5`](https://github.com/rsilvabr/jxl-photo/commit/becbba554168bcc667a620b1f13f9cd8e2aa4234) | 2026-12-19 | the move holds both files while it compares them; the wizard asks copy or move (round M2) |
| [v2.31.2-dev8](#v2312-dev8) | [`60f3648`](https://github.com/rsilvabr/jxl-photo/commit/60f364896fe3ed6863cf919294866dcfc38cee10) | 2026-12-20 | the minors of round M2's check and the release review's small items (round dev8) |

## v2.31.2-dev8

**Not published: a development version** (2026-12-20), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.2-dev8` in
its `xmpMM:History`. The last pass before v2.31.2: the minors of round M2's
check and three small items of the release review.

- `--move-originals`: the source is deleted through its held handle with
  POSIX semantics (`FileDispositionInfoEx`): its name goes at once, even
  while another program reads the photo sharing its delete (a viewer, the
  Explorer's thumbnails, an antivirus). It stayed "delete pending" until that
  program closed it, and a run in between could not read it (`UNREADABLE`,
  exit 1). Where the volume has no POSIX delete the old call is made, and a
  read-only photo is still kept (#1104).
- `--move-originals` elsewhere than on Windows (where nothing holds the
  files during the last compare): each file's change time is compared too,
  so a copy or a photo rewritten in place during the compare with its date
  put back keeps the source (#1105).
- The real-photo battery's move checks expect a read-only original to stay
  where it is (`ORIGINAL COPIED, SOURCE KEPT`, plan row V11) and make one
  read-only when the fixtures hold none: they failed on the read-only TIFF
  of the fixtures (215/217).
- The wizard: expert flags that leave a run nothing to send
  (`--on-imperfect list`, typed after the row's choice, wins) cannot stand
  with the *Imperfect photos* row's `[m]`. The review, the summary and the
  time confirmation said MOVED and the encoder then refused the run (exit 2,
  after the time was typed); now the `[x]` entry refuses such flags, the row
  says the move is refused, the command line has no `--move-originals`, and
  the run is refused before the time confirmation (#1106).
- A moving run without `--delete-skipped`: a source kept because its JXL is
  up to date gets one WARNING (the end of the run's, `ORIGINAL COPIED,
  SOURCE KEPT` or `ORIGINAL NOT SENT`); the gate's line is INFO. The hint
  "`--delete-skipped` lets `--move-originals` move it" is said only where
  it is true: not for a re-export (an older original is there) nor for a
  photo whose class the run does not send (#1107).
- `--move-originals` in modes 3 and 4, mode 8 and mode 0 without an output
  folder is refused (exit 2, nothing started): no original is sent there,
  and its INFO lines promised a move that never came (#1108).
- Words: a moving run without djxl names `--move-originals` as the reason
  (it said `--verify-roundtrip and the --provenance adopt scan`); the docs
  say that a photo another program holds open without delete sharing keeps
  the source, not only one held open for writing (#1109).
- The release review's three small items: the wizard's copy/move question
  and its note no longer say "(as before)" (a build that was never
  published); `tools/ui_tour.py` has a session for the *Imperfect photos*
  row and its `[c]`/`[m]` question; `--help`, `settings.md` and the guide no
  longer name the classes of imperfect photos by letter.
- The docs for the release: `upgrading.md` has one section, *v2.31.2 (from
  v2.31.1)*, in place of the seven development ones; the user pages name
  v2.31.2 instead of its development builds; the README lists the complete
  destination's guide.

## v2.31.2-dev7

**Not published: a development version** (2026-12-19), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.2-dev7` in
its `xmpMM:History`. Round M2: the minors of round M1's check, then the
wizard's question.

- `--move-originals`: the last compare before a source is deleted reads the
  copy first and the photo last, each through a handle held until the photo
  is deleted (on Windows no other program can write to either, rename a file
  over it or delete it meanwhile; the photo is deleted through that same
  handle), and compares each file's id with its size and date before and
  after. A photo rewritten in place during the compare with its size and
  date put back, or replaced by a file renamed over it, used to be deleted;
  now it is kept. A photo another program holds open without delete
  sharing, or a copy it holds open for writing, keeps the source (`cannot
  be held for the compare`) (#1100).
- `--move-originals`: before a source may move, each page's JXL of its photo
  (written by the run or skipped) is decoded and compared with the TIFF
  page, as a run that copies checks every page it writes; a page the run
  wrote that fails is the run's error, set aside as
  `<name>_jxlphoto-error.jxl`, and the source stays. A photo whose pixel
  check failed or could not run is copied but never moved: the next run
  tries again where the photo is (#1101).
- A temp file a kill left during the copy of an original is removed, once
  it is an hour old, by a later run that writes into its folder or leaves a
  recorded original out of it, also after the photo has moved (#1102).
- The words of a moving run: a moved photo is listed under its own meaning
  ("its original was moved into its JXL's folder"), never under "the source
  is kept"; `Sources MOVED: N` follows the originals line (the wizard's
  summary: `SOURCES MOVED` under `SOURCES DELETED`); a photo whose original
  the run moves has INFO lines only, and a source that stays has one
  WARNING, the send's or the release's (#1103).
- **The wizard asks copy or move.** On the review's *Imperfect photos* row,
  with `[D]` in a TIFF job that sends (*Complete destination* or
  *Everything matters*): `[c]` copy (the default) or `[m]` move
  (`--move-originals`). The review, the list before the run and the time
  confirmation say `MOVED`; the summary adds `SOURCES MOVED`. The answer is
  saved with the job and its preset (`advanced.move_originals`); a preset
  saved before copies, and a preset that deletes is still refused by
  `--run-preset`. Typed in the expert flags, `--move-originals` is refused
  and points to the row. The docs say where a moved original lives, what
  its backup is, and that its sidecars and catalogue entry stay behind.

## v2.31.2-dev6

**Not published: a development version** (2026-12-19), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.2-dev6` in
its `xmpMM:History`. Round M1, "move the original":

- `--move-originals` (the TIFF encoder only): in a run that deletes
  (`--delete-source`) and sends originals (`--on-imperfect complete|all` or
  a per-class `send`), the original is copied into its JXL's folder as
  before (compared and recorded), and then its source is deleted: copy,
  check, delete, never a rename, nothing written to the JXL or to the
  record. Before the delete the run asks again whether it was stopped,
  whether the photo has a class that is never sent, whether it changed
  since it was read, whether this run's delete gate proved its JXL (a mark
  the gate sets where it keeps a TIFF only for being imperfect: every page
  written or proven, every JXL at its place, out of staging), whether its
  JXL is at its place, whether the photo and the copy are two files and
  whether the record names the pair; then, under the record's lock, it
  reads both whole and compares them with the record's line. Any doubt
  keeps the source with `ORIGINAL COPIED, SOURCE KEPT` (a WARNING); a move
  says `ORIGINAL MOVED`, the summary line `M moved (their source deleted)`
  and `--summary-json` `originals_moved` (only with the option). Every
  interruption leaves the photo with or without its copy, or the copy
  alone: states the next runs already know. Refused, exit 2, without a
  delete, without a class sent, with `--restamp-moved` and in a `--serve`
  process; the wizard refuses it in the expert flags until it asks the
  question itself.
- The removal of an earlier copy whose photo now has a perfect JXL compares
  and deletes under the record's lock, which the move takes too (#1099).

## v2.31.2-dev5

**Not published: a development version** (2026-12-19), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.2-dev5` in
its `xmpMM:History`. The minors of the round 127R check (#1095–#1098):

- A one-file run, or a `--serve` job, on a file `jxlphoto_sent_originals.txt`
  names still writes nothing (exit 0), and now says so: a WARNING, and an
  entry in the run's list, in `--summary-json` and in the serve answer's
  `not_perfect` (class `safety_gate`, *what was done* `left out of the
  run`), so a program can tell "left out on purpose" from a failed
  conversion (#1095).
- `--run-preset` exits 2 when it refuses a preset before anything was
  started (options that cannot run together, a preset that deletes or
  replaces, its folder or manifest gone, a corrupt preset); it was 1, the
  code of a run that finished with errors (#1096).
- The WARNING for a recorded copy says its photo "is the photo the run
  converts" only when the run takes it; the INFO of an untouched copy names
  what is compared (the size recorded, the photo's date) (#1097).
- The guide of the complete destination and `upgrading.md` say what a
  decision by size and date cannot see, and how to end the WARNINGs of a
  library copied without its dates (#1098).

## v2.31.2-dev4

**Not published: a development version** (2026-12-19), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.2-dev4` in
its `xmpMM:History`. Round 127R, "a recorded copy is never a photo", the
re-plan after the check of fix pass 6 (#1089–#1094):

- A file that `jxlphoto_sent_originals.txt` names is left out of every run,
  in every job and layout, while its photo is there: another output folder,
  mode 2 into one folder and mode 5 stopped with "Duplicate output
  destination", mode 3 converted it into a folder inside the JXL folder,
  mode 8 took it as a source, and a run that did not take its photo
  refused it with `--overwrite` or a delete (#1089, #1090). Once its photo
  is gone it is left out while a file is at the output the run plans for
  it, and is the photo itself when nothing is there.
- Decided from the file system alone, for the encoder, the transcoder and
  the wizard's plan alike (#1091): no run reads a copy or its photo whole
  to decide, and "already there" comes from the record, the size and the
  date (#1092). The whole reads stay before a copy is made or removed.
- The words: an INFO line for an untouched copy, a WARNING that says the
  size or date differ from the record for any other, and one advice, "give
  it another name" (#1093). A copy whose photo was deleted is not
  converted again by `--overwrite` (a known limit).
- A record lost (deleted by hand, a restore without it) no longer stops
  every run: a file no record names, in the folder of its own JXL, byte for
  byte the same as the one other source of that JXL, is left out (#1094).
  It is the one change for a run that does not send.

## v2.31.2-dev3

**Not published: a development version** (2026-12-19), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.2-dev3` in
its `xmpMM:History`. Round 127 (#1043–#1088):

- **Send the original when the JXL is not perfect** (the encoder and the
  transcoder's JPEG/PNG → JXL; `--on-imperfect list|complete|all`, default
  `list`, and `--on-left-out`, `--on-content-out`, `--on-failed` per class;
  the setting `ON_IMPERFECT`). `complete` sends it when part of the picture
  is left out or there is no JXL, `all` also when only metadata is left out.
  Into the JXL's folder, under its own name; always copied, read back and
  compared: the photo's own file stays where it is, also in a run that
  deletes (the delete gate never deletes an imperfect photo's source).
  Never over a file, never
  in place or in modes 3 and 4, never for a photo kept by a safety rule, a
  policy or the environment, never in a serve process; refused with
  `--no-overwrite-guard` and with a derivative. A run that sends checks the
  pixels of every page it writes. A later run leaves the copy out of its
  sources while it is the same bytes, and removes it once the photo has a
  perfect JXL and its source is there with the same bytes. The wizard's
  review has the row *Imperfect photos*, saved with the job and its preset.
  [The complete destination](../guide_complete_destination.md).
- The five minors of round 126's last check: a dry run's refused TIFF keeps
  no "output written" entry (#1043); a JXL whose box cannot be read is
  listed `not_verified` (#1044), in plain words (#1045); `upgrading.md`
  names the one count that changed in dev2 (#1046).
- After the round's check (#1047–#1054): an output folder that is the input
  folder under another name (a junction, a `subst` drive, a share) is the
  source itself, never its copy: nothing is sent, removed or deleted there;
  with `--staging` the original goes to the JXL's final folder (and so does
  `jxlphoto_not_perfect.txt`); the wizard passes the choice only where its
  row offers it and checks the per-class flags typed in the expert flags.
- After the check of that fix pass (#1055–#1060): a photo's class is given
  where the problem is found, never read from words (a photo named
  `damaged.tif` refused by the overwrite guard is a safety refusal, never
  sent); a spelling whose file system gives no file id is "cannot tell":
  nothing sent, removed or deleted; a single-file run in modes 3 and 4 sends
  nothing; a photo saved again after its original was sent no longer stops
  modes 2, 5, 6 and 7: the older original there is left out with a WARNING,
  never overwritten nor removed, and the new version is converted (the
  owner's decision).
- After the check of fix pass 2 (#1061–#1066): every original sent is
  recorded in `jxlphoto_sent_originals.txt` of the JXL's folder, and only a
  recorded file is ever left out as an older original (any other file of
  that name behaves as before: the duplicate stop); an older original stays
  out after a deleting run archived the new version; a CMYK or
  arithmetic-coded JPEG cjxl cannot read is "not supported" and a
  `METADATA PARTIAL` an unexpected difference again, by the file's header
  and where it is raised; the encoder's metadata gate gives its class with
  its verdict; a source that cannot be read is the environment, never
  "damaged".
- After the check of fix pass 3 (#1067–#1075): the record of sent originals
  keeps no verdict -- what a recorded file is, is decided at every run from
  its line and the files as they are then, so no later run ends in exit 1
  after a deleting run was killed past its gate, and a photo given the
  copy's bytes back makes the copy its copy again; a recorded original whose photo
  is gone is left out with a WARNING while a JXL of that photo is there
  (never "delete it"; an original a deleting run moved beside its JXL no
  longer ends every later deleting run in exit 1), and is a photo of the
  run when there is none; a CMYK,
  arithmetic-coded or 4:1:1 JPEG is "not supported" wherever its frame
  header lies (a print profile of 2 MB before it); an older original is in
  its folder's list file; the wizard's plan needs the recorded photo; the
  record names its photo relative to its folder, is never written over
  another program's file of that name, and two runs at once into one folder
  take turns; a version put back from a backup is "another version", never
  "an older original".
- After the check of fix pass 4 (#1076–#1083), the owner's decision of
  2026-12-19: this version only COPIES an original (#1076: the builds of
  the fix passes moved it when the run deleted; a move gets a round of its
  own, and a "moved" line those builds wrote is read as "nothing was sent
  here"). The record of sent originals keeps a photo whose name starts with
  `#` or holds U+0085, U+2028 or U+2029 (#1077); it names the photo's place
  as its JXL does, so a moved tree keeps an older copy out of every run
  (#1078); its line and the copy's name are written under one hold of the
  lock (#1079); a lock that cannot be made fails at once with the real
  reason, not after 60 s as "held by another run" (#1080). A JPEG with any
  sampling factor other than 1 or 2 (4:2:2 written 4x1/2x1/2x1, a grey 4x1)
  is "not supported" and sent (#1081). A copy the user edited after
  deleting its photo is left out with a WARNING that says what to do, and is
  never converted over its JXL (#1082). `upgrading.md` describes the round
  as it is (#1083).
- After the check of fix pass 5 (#1084–#1088): the advice for a copy edited
  after its photo was deleted says to convert it under another name, never
  at the photo's path while its JXL holds another version (#1084); a copy
  edited while its photo is there is left out with a WARNING instead of
  stopping every run of the tree (#1085); an older original is never called
  one to delete (#1086); the decoder and the transcoder's decode never write
  over a recorded original, with `--overwrite` too (#1087); a deleting run
  without `--delete-skipped` copies the original of an up-to-date imperfect
  photo and says "already there" for one already copied (#1088).

## v2.31.2-dev2

**Not published: a development version** (2026-12-18), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.2-dev2` in
its `xmpMM:History`. Round 126 (#1022–#1028):

- **The list of every photo that did not become a perfect JXL.** Each
  source whose output is not a perfect copy is named with a class
  (`picture_left_out`, `metadata_left_out`, `metadata_unexpected`, `pixels`,
  `damaged`, `unsupported`, `environment`, `safety_gate`, `policy`), its
  reason, its output and what was done: in a block at the end of the run
  (WARNING lines), in the `not_perfect` key of `--summary-json` and of a
  serve answer, in the wizard's summary of a folder list (instead of "see
  the child logs for why"), and in `jxlphoto_not_perfect.txt` in the
  destination folder. A JXL that leaves part of its source out carries
  `jxlphoto-leftout:picture:<what>` or `jxlphoto-leftout:metadata:<what>`,
  so a later `--sync` run lists it again (#1024). Nothing deletes more than
  before, and the exit codes do not change.
  [The list](../guide_delete_safely.md#the-list-of-imperfect-outputs).
- The transcoder compares the pixels of every lossy JXL it writes, with or
  without a delete (#1022); one below its PSNR floor is set aside as
  `<name>_jxlphoto-error.jxl` and the next run converts the source again
  (#1023). Whether a photo meets it depends on the picture: on 70 real
  JPEGs, none at `--distance` 1, 3 or 6, two at 10.
- After the round's check (#1029–#1034): a dry run lists what the real run
  would list before writing; an up-to-date master's mark keeps it on the
  list; a layered TIFF is one entry; a failed or refused conversion has no
  "the output is written" entry; with a staging folder, a JXL that fails its
  pixel check reaches its folder as `_jxlphoto-error.jxl`. After the check of
  that fix pass (#1035–#1042): the encoder's dry run lists the TIFFs it
  refuses by their header and the EXIF tags a master cannot hold; a damaged
  up-to-date master never stops a run (listed `not_verified`).
- The lossy distance floor is known only for libjxl 0.11 (0.01), 0.12 and
  0.13 (0.05): with another version the record keeps the distance asked and
  `MASTER_MAX_DISTANCE` judges it as 0.05 (#1025). The version is also read
  from the banner of each encode, and a record whose writer is unknown is
  judged cautiously (#1027); the advice under a limit below the floor is
  the one that works for that file (#1026), and a floor that is not known
  is said as a judgement (#1028).

## v2.31.2-dev1

**Not published: a development version** (2026-12-18), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.2-dev1` in
its `xmpMM:History`. Round 125: the fixes of the review of rounds 113–124
read as one change, two notes of the owner and its check's two findings
(#1014–#1021):

- `--strip` (or `STRIP_METADATA = True`) with `--delete-source` is refused
  by the encoder (exit 2), as the decoder refuses `--none --delete-source`:
  such a JXL holds none of the TIFF's EXIF, XMP, IPTC or GPS. The wizard's
  "Strip metadata" cannot go with Delete originals (#1014).
- A TIFF with two things a JXL cannot hold (Photoshop layers and DNG private
  data, say) converts again and keeps its TIFF; its `Not carried` line names
  both (v2.31.1 made it an error with no JXL) (#1015).
- The recompressor's in-place swap of a multi-page document reads each
  page's tag box and its mark again right before the swap, as it does for
  one file (#1016).
- `Metadata left out` gives the real reason for Photoshop layers, DNG
  private data and Photoshop resources (#1017).
- The encode record names the distance cjxl really encoded at: with libjxl
  0.12 or newer, `--distance 0.01` is recorded `d=0.05`, which is what cjxl
  encodes ([known issues](../known_issues.md)); `MASTER_MAX_DISTANCE` compares
  the same distance (#1018), for an existing master's record too: `d=0.01`
  and `d=0.05` of one encode get one answer, and below the floor the log
  says that only `--distance 0` meets the limit (#1020). A cjxl whose
  version cannot be read gets no guessed floor in the record (#1021).
- A derivative run's "got NO derivative" names the option that writes each
  file (`--jbrd-policy convert` for a JPEG archive); the wizard ends a run
  that skipped every file with a line that says so (#1019).

## v2.31.1

**Released 2026-12-11**, the stable release after [v2.31.0](#v2310). It holds the
twenty-four development versions since v2.31.0 — [dev1](#v2311-dev1) to
[dev24](#v2311-dev24), whose technical notes follow — and its code is dev24's,
with the version number only. [v2.31.1-rc1](#v2311-rc1) was prepared on
2026-12-08 (from dev17) but **never published**: the owner went on to round 124
instead, so there is no GitHub release for it, only a local git tag, and no
test release of v2.31.1 exists. Most of this release closes edge cases: a
damaged file, a file another program held or changed during a run, a metadata
value a conversion rewrote, an unusual combination of options. Against v2.31.0:

**Damaged files are errors.** A TIFF, JPEG or PNG that is damaged or cut short
(a strip missing, a JPEG cut before its end, a PNG whose checksum fails) is an
`ERROR`: nothing is written for it and it is never deleted. The codecs used to
fill the missing part and the run said OK (dev14, dev15).

**An integrity record in every master.** A lossless JXL has no checksum of its
own: a single bit changed on the disk decodes without an error, to other
pixels. Every JXL encoded from pixels now carries `jxlphoto-codesum`, a hash of
its picture data, and a JXL that does not match it is an error — never decoded,
replaced in place or taken as proof for a delete (dev16). Masters written
before have no record and are used as before.

**Every output is read back and compared with its source** (dev18, enforced in
dev24). The script reads the file it wrote and its source and compares their
metadata tag by tag: the EXIF directories as stored, the XMP, IPTC, Photoshop
and maker-note fields as ExifTool reads them, the TIFF tags carried as
markers, the ICC profile, the page count, the JPEG segments and PNG chunks a
lossy conversion leaves out. What the conversion changes on purpose passes;
what the output cannot hold is said per file (`Metadata left out`) and keeps
the source at every delete and every in-place replacement; any other
difference, and a check that cannot run, is the file's error (exit 1) and the
output does not take its final name. The run counts them (`Metadata: N file(s)
with something left out, M with an unexpected difference`; `metadata_left_out`
and `metadata_unexpected` in `##JXLSUM##`). Over every route on the owner's
real files: no unexpected difference (dev24).

**EXIF and XMP as stored** (dev19–dev22). The master, the decoded TIFF, the
recompressed JXL and the transcoder's lossy JXLs and exports carry the source's
EXIF block byte for byte in type, count and value: maker notes whole, no
mandatory tag added by ExifTool, each page of a multi-page TIFF with its own
EXIF (a later page without any gets page 0's, marked `jxlphoto-exif:inherited`).
The XMP is copied as one block, values and namespaces as written. An ExifTool
older than 12.71 (no `NoMandatory`) adds those tags: the run warns once and
reports them, the source is kept (dev24). The recompressor takes
`--exiftool-ignore-minor`, as the decoder does (dev21).

**Deletes compare pixels, and ask more of a finer master.** Before a JPEG or
PNG is deleted after a pixel encode, its JXL is decoded and compared with it
(dev15); the decoder deletes a JXL only when the TIFF it wrote reads back with
the same pixels (dev14); a recompression that deletes or replaces in place
compares each re-encode (dev6); every delete and every swap checks, right
before it acts, that the file it judged is still that file (dev6). The lossy
round-trip check asks 32 dB of PSNR up to distance 0.1, 25 dB up to 0.25, 22 dB
up to 0.5 and 20 dB above (it was 20 dB at every distance), and the JPEG
transcoder's lossy delete asks 25 dB: below it the file is an error and its
source is kept (dev23, dev24). A TIFF encoded above
distance 0.1 is kept (`MASTER_MAX_DISTANCE`, dev3).

**What a conversion leaves out is said, or carried.** A lossy JPEG or PNG →
JXL names, per file, what its JXL does not hold, and `--delete-source` keeps
that source (dev17). A PNG's resolution, date, significant bits, background
and text chunks, and its colour chunks, ride in its JXL as markers (up to 4 KB)
and a PNG exported from it gets them back; a TIFF's private tags and Photoshop
resources over 4 KB ride in a `uuid` box of the master (`jxlphoto-tagbox`, up
to 64 MB each) and the decoder writes them back byte for byte, so such a TIFF
may be deleted once the box is checked, and a box that is gone or changed keeps
it (dev23).

**"Cannot tell" is never "nothing there".** A JPEG archive held open by another
program for an instant, an XMP ExifTool cannot parse, a JXL header nothing
could read, an output or source that cannot be looked at: each is kept or
refused, never taken for a file without a mark or for one that is not there
(dev4, dev5, dev23). Only a faithful copy proves a source archived (dev7).
`--delete-skipped` reads an existing output and compares it with its source
too, every page of a TIFF the decoder finds already there included: a master
without its source's metadata keeps its TIFF (dev24). That check is cautious
with an output an earlier version wrote: what that version's ExifTool copy
changed without changing a value passes, any other difference keeps the
source ([known issues](../known_issues.md)).

**The TIFF that comes back is the TIFF that went in.** Each page of a
multi-page TIFF keeps its own resolution, EXIF and XMP; the whole IPTC block
and numeric private tags travel in the master; a Capture One export comes back
with its preview page; every page comes back at its own bit depth (dev9). A TIFF decoded from a lossy
JXL that keeps its profile in its codestream only holds the photo's own
profile, no longer djxl's linear sRGB (dev24, [known issues](../known_issues.md)).

**Exports and lineage.** An 8-bit export with a colour conversion is converted
from 16 bits (more exact); a lossy JPEG → JXL keeps its IPTC fields and its
encode record; a PNG follows its master's depth; a recompression puts other
programs' boxes back (dev10); a JPEG or PNG export records its image data, and
one edited since is not written over by a sync (dev2); a PNG exported through
ImageMagick no longer holds a text chunk for every property it read (dev24).

**Ctrl+C, the wizard and the rest.** A Ctrl+C lets the files in progress
finish (dev2). The wizard says and sends what the script does (dev8) and `<`
goes back one step in a New job (dev13); `python jxl_photo.py setup` checks and
fixes the tools on PATH (dev1, dev2). A relative input works in every mode, a
staging or temp folder inside the input is refused, and the recompressor's
output folder inside its input works from the second run on (dev11, dev12). The
D50 patch is off by default. A staged output gone before its move is an error
(`STAGING FILE MISSING`, dev23).

249 bugs fixed, #765–#1013 (rounds 96–124,
[bug tracker](bug_tracking_since_v1.0.md)). What an existing command line does
differently: [upgrading](../upgrading.md#v2311-from-v2310-what-an-existing-command-line-does-differently)
— among them, do not recompress or re-encode with a version before 2.31.1 what
this version wrote. The files earlier versions wrote wrong, how to find and fix
them: [known issues](../known_issues.md).

**Verification.** With libjxl 0.13.0: 6517 tests pass (4 skipped); the
real-photo battery passes all 201 checks, in folders named with Japanese
characters, `[ ]`, a space and `%`; photo-backup's contract test passes (34,
JP-1 to JP-24). Every route was run on copies of real photos with the metadata
of every output compared with its source: no unexpected difference.
v2.31.0 and v2.31.1 were run side by side on the same copies of real photos
(27 scenarios): the same exit codes and the same pixels at every step; what
differs is this release's own (the metadata check's lines and counts, the
integrity record, the EXIF as stored). Every round was checked by an
independent review, and every fix has a test that fails without it.

### Development builds

Tagged in git only, never published (no GitHub release, no exe). Each one's
notes are in its own section below.

| Tag | Commit | Date | What |
|---|---|---|---|
| [v2.31.1-dev1](#v2311-dev1) | [`d99296d`](https://github.com/rsilvabr/jxl-photo/commit/d99296d55646b34f660c30aae8a5bcf50f4a2a14) | 2026-11-27 | Python 3.13's thread for a child's input; the recompressor's counts in the manifest table (rounds 96–97) |
| [v2.31.1-dev2](#v2311-dev2) | [`ff1bc80`](https://github.com/rsilvabr/jxl-photo/commit/ff1bc80f752f096eb0d53c45532f80d577de4585) | 2026-11-28 | Ctrl+C stops the tools; an edited export is not written over; the checksums lock survives a killed writer (round 98) |
| [v2.31.1-dev3](#v2311-dev3) | [`ba22530`](https://github.com/rsilvabr/jxl-photo/commit/ba225303e4a91472da03b8ff98b4775fd39ba702) | 2026-11-28 | `MASTER_MAX_DISTANCE`: a TIFF encoded above distance 0.1 is never deleted |
| [v2.31.1-dev4](#v2311-dev4) | [`b05ad5b`](https://github.com/rsilvabr/jxl-photo/commit/b05ad5be3b21dc7a96f272f78f56d95c14b7255e) | 2026-11-30 | a file that could not be read is never taken for one without a record (round 99) |
| [v2.31.1-dev5](#v2311-dev5) | [`ed78b0b`](https://github.com/rsilvabr/jxl-photo/commit/ed78b0bddae56524a7aaaeda28abf2a7b908c893) | 2026-11-30 | an XMP ExifTool could not parse is never read as "no tag" (round 100) |
| [v2.31.1-dev6](#v2311-dev6) | [`8cb9ffa`](https://github.com/rsilvabr/jxl-photo/commit/8cb9ffa073ad5e72be6a14a47a249e78e55de764) | 2026-11-30 | the file a gate judged is checked again right before it acts (round 101) |
| [v2.31.1-dev7](#v2311-dev7) | [`508d6e0`](https://github.com/rsilvabr/jxl-photo/commit/508d6e0d2104d65a432850117b3ec5fbff0b64da) | 2026-11-30 | only a faithful copy proves an archive; a file of another origin is not written over (round 102) |
| [v2.31.1-dev8](#v2311-dev8) | [`3594760`](https://github.com/rsilvabr/jxl-photo/commit/359476011557c4a908fd917a87b98cefbf05ba98) | 2026-11-30 | the wizard says and sends what the script does (round 103) |
| [v2.31.1-dev9](#v2311-dev9) | [`1670696`](https://github.com/rsilvabr/jxl-photo/commit/167069663754af9cee7b25852acfc2004f3514a3) | 2026-11-30 | the TIFF that comes back keeps every page's own tags, its IPTC and private tags (round 104) |
| [v2.31.1-dev10](#v2311-dev10) | [`26dd46e`](https://github.com/rsilvabr/jxl-photo/commit/26dd46ec40302587c678aa4133df47a1757f849b) | 2026-11-30 | exports converted at 16 bits, IPTC kept in a lossy JPEG → JXL, a recompression keeps other programs' boxes (round 105) |
| [v2.31.1-dev11](#v2311-dev11) | [`85342e7`](https://github.com/rsilvabr/jxl-photo/commit/85342e74295e2b303b4ee9f6a1cb37d10bdf6eb9) | 2026-12-01 | gates hold on every "cannot tell"; box rewrites are atomic; an unreadable TIFF is an error (round 106) |
| [v2.31.1-dev12](#v2311-dev12) | [`fbbd242`](https://github.com/rsilvabr/jxl-photo/commit/fbbd242ce57abb9c100375b1ba3e1e0e3bd47bf5) | 2026-12-01 | renamed output folders, long temp paths, relative inputs, clearer exit codes (round 107) |
| [v2.31.1-dev13](#v2311-dev13) | [`c16c981`](https://github.com/rsilvabr/jxl-photo/commit/c16c9812af0773181e0ca8325dde8f63075f244d) | 2026-12-01 | a recovered JPEG copy leaves the sources only when its content proves it; messages, setup, wizard (rounds 108–112) |
| [v2.31.1-dev14](#v2311-dev14) | [`9e0fa73`](https://github.com/rsilvabr/jxl-photo/commit/9e0fa7384a371b021bae4392a8d6e117b42c8e45) | 2026-12-07 | a damaged or cut-short TIFF is an error, never archived or deleted (round 113) |
| [v2.31.1-dev15](#v2311-dev15) | [`d29e974`](https://github.com/rsilvabr/jxl-photo/commit/d29e974ba3b2ed063a7531db359f860e57528fe0) | 2026-12-07 | a damaged JPEG or PNG is an error; the transcoder compares pixels before it deletes (round 114) |
| [v2.31.1-dev16](#v2311-dev16) | [`d10a9be`](https://github.com/rsilvabr/jxl-photo/commit/d10a9be27e79152efdfed858a5456af76b467e44) | 2026-12-08 | every JXL encoded from pixels carries an integrity record of its picture data (round 115) |
| [v2.31.1-dev17](#v2311-dev17) | [`3f78567`](https://github.com/rsilvabr/jxl-photo/commit/3f7856793007273e57dff9dc48d27370a176e8d2) | 2026-12-08 | what a conversion leaves out is said per file and keeps the source (round 116) |
| [v2.31.1-dev18](#v2311-dev18) | [`af6bc1b`](https://github.com/rsilvabr/jxl-photo/commit/af6bc1b393ccf207280627382dfbcaaaab2fc91e) | 2026-12-08 | every output read back, its metadata compared with its source (report only) (round 117) |
| [v2.31.1-dev19](#v2311-dev19) | [`474b09c`](https://github.com/rsilvabr/jxl-photo/commit/474b09cc1e3a276fb48d652ac7230deaf5a24e1b) | 2026-12-08 | the encoder writes the TIFF page's EXIF as stored (round 118) |
| [v2.31.1-dev20](#v2311-dev20) | [`323687a`](https://github.com/rsilvabr/jxl-photo/commit/323687a28fd77afca628b4fddee95fd359cb160e) | 2026-12-08 | the decoder writes each page's EXIF as stored (round 119) |
| [v2.31.1-dev21](#v2311-dev21) | [`72ebcca`](https://github.com/rsilvabr/jxl-photo/commit/72ebcca4c1d16e432e0e48bd5e3274315fec9d20) | 2026-12-09 | the recompressor writes the master's EXIF as stored (round 120) |
| [v2.31.1-dev22](#v2311-dev22) | [`a8b2c66`](https://github.com/rsilvabr/jxl-photo/commit/a8b2c666ea2a3fdadadf75a638c11a02791d9003) | 2026-12-09 | the transcoder writes EXIF and XMP as stored (round 121) |
| [v2.31.1-dev23](#v2311-dev23) | [`68d8683`](https://github.com/rsilvabr/jxl-photo/commit/68d8683430eda75070f0025bf0a9812aefb1d0e4) | 2026-12-09 | counters, fail-open leftovers, a PNG's chunks and a TIFF's large private tags (rounds 122–123) |
| [v2.31.1-dev24](#v2311-dev24) | [`c5ddfc9`](https://github.com/rsilvabr/jxl-photo/commit/c5ddfc9932fdc0443902d9a4a2786ca7f378bf4e) | 2026-12-10 | the metadata check decides: what an output cannot hold keeps its source (round 124) |

## v2.31.1-dev24

**Not published: a development version** (2026-12-09), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev24` in
its `xmpMM:History`. Round 124 of the cross-review fixes, and the fixes of
its check (#1005–#1013):

- The metadata check decides. Every output is compared with its source,
  tag by tag; what a conversion changes on purpose passes, what the output
  cannot hold (a JPEG's comment, an XMP copied by name, a private TIFF tag
  over the tag box's limit) is said per file (`Metadata left out`) and keeps
  the source at every delete and in-place replacement, and any other
  difference is the file's error (exit 1). The run counts them
  (`Metadata: N file(s) with something left out, M with an unexpected
  difference`; `metadata_left_out`, `metadata_unexpected` in
  `##JXLSUM##`) (#995).
- An ExifTool older than 12.71 adds the tags the EXIF standard calls
  mandatory to every block it writes: the run warns, and those tags keep
  the source (#996).
- A maker note ExifTool rebuilt must still read every value of the
  original's (previews aside) (#997); the EXIF editor never writes over a
  Nikon note's data past its declared size (#998).
- A Canon DPP JPEG whose XMP is copied by name keeps its source (#999); the
  transcoder's lossy delete asks for 25 dB of PSNR (#1000); the encoder's
  delete checks the tag box's mark of every page (#1001).
- A PNG exported through ImageMagick no longer holds a text chunk for every
  property ImageMagick read (#1002); a derivative of a JPEG archive keeps
  its profile's bytes (#1003).
- The check's readers were fixed on the owner's real files: what it called a
  difference and was none (a later TIFF page without XMP of its own, the
  decoded TIFF's single XMP packet, a grey page's profile, libjxl's and the
  toolkit's profile of one encoding, a PNG's colour chunks, XMP in UTF-16/32)
  is no longer one (#1004).
- The decoder's `--delete-skipped` compares every page of an existing TIFF
  (#1005); a maker note of the source's size must hold its bytes, apart
  from the offsets that moved with it (#1006); a TIFF decoded from a lossy
  JXL that keeps its profile in its codestream only holds the photo's own
  profile, not djxl's linear sRGB ([known issues](../known_issues.md), #1007).
- An output an older version wrote is not held back for what its ExifTool
  copy changed without changing a value (#1008); a lossy JXL the
  transcoder wrote below its 25 dB floor is the file's error (#1009).

## v2.31.1-dev23

**Not published: a development version** (2026-12-09), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev23` in
its `xmpMM:History`. Rounds 122 and 123 of the cross-review fixes:

- A file reported written whose copy in the staging folder is gone when its
  folder leaves staging is an error now (`STAGING FILE MISSING`), in the
  summary, the `##JXLSUM##` line and the exit code; it was a warning counted
  as success (#978).
- An existing output or source that cannot be looked at (access refused) is
  never taken for "not there" by a step that decides to write over a file
  or delete one: the conversion is the file's error, the delete gate keeps
  the source (#979, #980).
- `--icc-profile` with a profile whose name holds `[ ]` (or another
  character ImageMagick reads as a pattern) converts to that profile, not to
  a neighbour whose name the pattern matches (#981).
- The wizard's tool download and settings reset leave files of the same
  name alone (`.bak`, then `.bak2`, ...) (#982).
- A PNG converted to JXL carries the chunks a JXL has no place for -- the
  resolution (`pHYs`), the date (`tIME`), the significant bits (`sBIT`), the
  background colour (`bKGD`) and text chunks other than EXIF/XMP, up to
  4 KB -- and its colour chunks, as markers; a PNG exported from that JXL
  gets them back, without the colour chunks the PNG did not have. A PNG
  whose chunks all ride may be deleted by its conversion; one with more is
  kept as before (#983).
- A JPEG whose XMP packet ExifTool refuses converts again, its XMP copied
  by name; `--compress-metadata` holds on the lossy route; the markers of
  each output are read back (#984-#986).
- The recovered JPEG keeps the `.jpg` extension whatever the original's was
  (`.JPG`, `.jpeg`): documented, unchanged.
- A TIFF's private tags larger than 4 KB and its Photoshop image resources
  larger than 4 KB (a Lightroom or Photoshop TIFF's, with its preview) ride
  in a box of the master, up to 64 MB each, and the decoder writes them back
  byte for byte; such a TIFF may now be deleted by its conversion, once the
  box is checked against it (#987).
- The master names its box with a `jxlphoto-tagbox` mark in its XMP, and a
  box that is gone, emptied or changed (a program that rewrote the file)
  keeps the TIFF, the JXL and the source of a recompression: a decode is
  the group's error, a recompression whose new file lost the box is the
  file's error, a 16-bit PNG export never deletes a master with a box (a PNG
  cannot hold those tags), and the decoder compares the tags with that
  JXL's own page (#989-#992).
- A file that cannot be looked at is kept when a write fails, and a move
  out of staging onto a name that cannot be looked at does not begin
  (#993).
- A PNG with fewer than 8 significant bits comes back as an 8-bit PNG, its
  background colour included (#994).
- The round-trip check of a lossy master asks a PSNR that goes by its
  distance: 32 dB up to 0.1, 25 dB up to 0.25, 22 dB up to 0.5, 20 dB above
  (it was 20 dB at every distance) (#988).

## v2.31.1-dev22

**Not published: a development version** (2026-12-09), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev22` in
its `xmpMM:History`. Round 121 of the cross-review fixes, the JPEG
transcoder's metadata:

- A JPEG or PNG converted lossy to JXL (`--force-convert`) gets its EXIF
  block as stored (the JPEG's APP1, the PNG's `eXIf`), maker notes
  included, and every JPEG or PNG exported from a JXL gets the JXL's block
  as stored; the export's own EXIF edits (the orientation, the EXIF
  thumbnail and sizes of a turned picture, a resize's sizes, the Interop
  index of a colour conversion) are made in the block. Nothing is rebuilt
  or added any more: a Nikon's contrast curve and preview stay, no
  mandatory tag is invented, a PNG's Interop tags stay (#972, #974). A
  block that cannot be read, that ExifTool refuses, or that would outgrow a
  JPEG's EXIF segment is copied tag by tag as before (log line `EXIF copied
  tag by tag`).
- The XMP is copied as one block: values as written, every namespace kept;
  a JPEG's Extended XMP is put back together (#973). A packet too large for
  one JPEG segment, or one ExifTool will not edit, is copied field by field
  (`XMP copied by name`).
- A JPEG's IPTC record rides in its lossy JXL as `jxlphoto-tifftag:33723`
  (a TIFF decoded from it gets the block), and a profile cjxl turned into
  its own colour description as `jxlphoto-iccprofile` (#975, #976).
- A JPEG whose EXIF ExifTool calls malformed is encoded once (the second
  encode of #639 is gone), and one whose maker notes ExifTool cannot parse
  (Nokia N73, HTC Desire 626) converts instead of being an error (#977).
- The lossless JPEG archive is untouched: on the 75 test JPEGs it writes
  the same bytes as dev21.

## v2.31.1-dev21

**Not published: a development version** (2026-12-08), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev21` in
its `xmpMM:History`. Round 120 of the cross-review fixes, the
recompressor's EXIF:

- A re-encode, a derivative and a file replaced in place get the source
  JXL's EXIF block as stored (`-Exif<=` with `-api NoMandatory=1`), not a
  copy tag by tag: rationals keep their numbers, the tags the standard
  calls mandatory are no longer added, and the private tags an older
  master or another program's JXL holds in IFD0 stay where they were
  (#971). cjxl's own copy of the EXIF is taken out of the new file first.
  The block is the file's last write: byte for byte when the run edits
  nothing in it; the orientation reset of a JXL made from a JPEG, a
  derivative's sizes and `--encode-tag software` are made in the block
  itself, each value where it was (a size stays a LONG, a firmware's padded
  Software keeps its spaces) and the maker note untouched. On the owner's 70
  test JPEGs as resized derivatives this writes as many files as dev20, with
  every maker note at its own place.
- A source whose EXIF box cannot be read is the file's error (an in-place
  group is left as it was), never a file without EXIF; an empty one is no
  EXIF.
- `--exiftool-ignore-minor` (`EXIFTOOL_IGNORE_MINOR`), as in the decoder:
  ExifTool's `-m` for a master whose maker notes it cannot parse, needed
  only when the block cannot be edited in Python (it would no longer fit a
  JPEG) and ExifTool edits it; refused with `--delete-source` and in place
  (exit 2), and by the wizard before the HHMM. The wizard offers it for
  JXL → JXL.

## v2.31.1-dev20

**Not published: a development version** (2026-12-08), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev20` in
its `xmpMM:History`. Round 119 of the cross-review fixes, the decoder's EXIF:

- Each page of a decoded TIFF gets the EXIF block its JXL holds, as stored:
  every tag of IFD0, ExifIFD, GPS and Interop with its type, count and
  bytes, written in Python right after the pixels and read back before
  anything else runs. ExifTool no longer rewrites values or adds the tags
  the standard calls mandatory, tifffile's resolution of 1/1 is gone from a
  page that had none, and a `SampleFormat` of 4 (void) comes back (the
  encoder now keeps it in the master's block).
- The pages after the first keep their own tags (`Software`,
  `ImageDescription`, `PageName`, their own ExifIFD), and page 0 takes
  none of theirs. A later page whose ExifIFD or GPS was page 0's in the
  original (`jxlphoto-exif:inherited`) gets none again.
- A `Software` or `ImageDescription` of the original is no longer removed
  when its value looks like tifffile's default.
- Page 0's maker note is copied by ExifTool; a later page's goes in as
  stored with its offsets moved, or is left out with a WARNING (`Not
  carried into the TIFF`) and the JXL kept (`jxlphoto-reduced:exif`). A
  maker note that does not land whole, or a patch that does not read back,
  is the file's error. A page-0 note ExifTool rebuilt on its copy (most
  cameras' JPEGs) is judged by what ExifTool reads in both files: the same
  values, apart from the offsets and a preview kept outside the note.
- The layout tags of a JPEG's EXIF (`YCbCrSubSampling`, the old JPEG
  tables) never go into the TIFF; a pointer's tag inside an EXIF directory
  and a later page's maker note that may count its offsets from itself are
  left out with the WARNING; a later page marked inherited whose group has
  no page 0 keeps its own EXIF (#966–#970, found by the round's check).
- A JXL whose EXIF cannot be read as stored is copied tag by tag as before,
  with a WARNING.
- The metadata check of the decoder (`jxl->tiff`) counts no EXIF
  difference on the cross-review's files and the owner's real TIFFs.

---

## v2.31.1-dev19

**Not published: a development version** (2026-12-08), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev19` in
its `xmpMM:History`. Round 118 of the cross-review fixes, the encoder's EXIF:

- The master's EXIF is built from the TIFF page's own directories (IFD0,
  ExifIFD, InteropIFD, GPS) and written as one block: every tag keeps its
  type, count and bytes, unknown tags included; ExifTool no longer rewrites
  values or adds the tags the standard calls mandatory. The layout tags and
  what rides as a `jxlphoto-tifftag` token stay out of it.
- The maker note is copied by ExifTool after the block (it moves it and
  corrects its offsets), the same way for a TIFF in a folder whose path has
  a `%`; one it cannot copy cleanly goes in as stored, at the place it had
  in the TIFF, with a WARNING -- or, when it cannot sit there and the
  offsets inside it depend on its place, is left out and the TIFF kept by a
  delete. These EXIF writes come last, after every other metadata write:
  a TIFF whose maker note ExifTool cannot parse was an error before (every
  later write was refused) and is now archived.
- Each page of a multi-page TIFF keeps its own EXIF; a later page without
  any gets page 0's and the mark `jxlphoto-exif:inherited`.
- A tag the block cannot hold (over 1 MiB, a 64-bit or IFD type) is said
  per file and a delete keeps the TIFF.
- When the TIFF's directories cannot be read in Python, the EXIF is copied
  tag by tag as before, with a WARNING.
- The recompressor's copy no longer adds mandatory EXIF tags, and neither
  does the copy of a TIFF in a folder with `%` in its name; a derivative
  still carries the master's `YCbCrPositioning` and
  `ComponentsConfiguration`.
- The metadata check of round 117 sees more: a maker note moved by ExifTool
  is told from a changed one; an XMP property ExifTool renames on reading
  is one difference, and its allowance matches; the structure keys are not
  compared again as text; a valid empty XMP packet is "no XMP"; the
  structure tokens' rules are a table the check runs, and it now also holds
  the group, thumbnail, scan and provenance tokens to the TIFF (a later page's
  origin read from the file, as the encoder reads it). It also compares the
  EXIF's byte order, says a maker note whose bytes sit at another place with
  offsets now pointing outside it, compares ExifTool's reading of a maker
  note whose bytes are unchanged, says `jxlphoto-exif:inherited` on a page 0,
  and lets Windows' `Padding` go only when it holds padding. On the owner's
  real TIFFs, a master's page 0 goes from 3-7 differences to none.

---

## v2.31.1-dev18

**Not published: a development version** (2026-12-08), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev18` in
its `xmpMM:History`. Since v2.31.1-rc1 (never published) -- round 117 of the cross-review
fixes, a metadata check that only reports:

- After each conversion the script reads the file it wrote and its source
  and compares their metadata tag by tag: the EXIF directories as stored
  (each tag's type, count and bytes, both ways, so a tag added shows as well
  as a tag lost), the XMP, IPTC, Photoshop and maker-note fields as ExifTool
  reads them, the TIFF tags carried as `jxlphoto-tifftag` tokens, the ICC
  profile, the page count, and the JPEG segments and PNG chunks a lossy
  conversion leaves out. One INFO line per output says how many differences
  it found (`metadata check: N difference(s) (<route>)`); the log file's
  DEBUG lines name each one.
- Nothing else changes: no file is refused, kept or deleted because of it.
  The differences it finds today -- EXIF values rewritten by ExifTool's copy,
  tags it adds or leaves out, a page's own tags in a multi-page TIFF, a maker
  note rebuilt by the lossy JPEG route, XMP copied by name -- are fixed in the
  next rounds, which then make the check a verdict route by route.
- About 0.04-0.12 s per output with ExifTool kept open (two real TIFFs of 6
  and 77 MB and their masters, measured 2026-12-08).
- After the round's check, the check sees more: an XMP packet ExifTool cannot
  read is a difference ("unread"), not "no XMP"; an XMP value is compared as
  the text the file stores (`10/2500` against `1/250`, `15.10` against
  `15.1`); the toolkit's structure tokens (bit depth, grey, SubfileType,
  extra samples, page index and count) are held to the TIFF page and kept
  from one JXL to the next; a profile that lives only in a JXL's codestream is
  compared by its colour encoding, or said "cannot compare"; a maker note
  whose bytes differ is said as such, next to what ExifTool reads of it; a
  route the check does not know is a difference, and the transcoder no
  longer names one ("image->jxl"). Not every conversion runs the check: the
  lossless JPEG archive, `--strip`, the decoder's `none` mode and a file
  whose metadata copy failed do not.

---

## v2.31.1-rc1

**Not published: prepared 2026-12-08 as a test release of v2.31.1, tagged in
git only (no GitHub release, no exe); its changes are in [v2.31.1](#v2311).**
The last stable release is [v2.31.0](#v2310). It holds the seventeen development
versions since v2.31.0 — [dev1](#v2311-dev1) to [dev17](#v2311-dev17), whose
technical notes follow — and its code is dev17's, with the version number
only. Most of it closes edge cases: a damaged file, a file another program
held or changed during a run, an unusual combination of options. Against
v2.31.0:

**Damaged files are errors.** A TIFF, JPEG or PNG that is damaged or cut
short (a strip missing, a JPEG cut before its end, a PNG whose checksum
fails) is an `ERROR`: nothing is written for it and it is never deleted. The
codecs used to fill the missing part and the run said OK (dev14, dev15).

**An integrity record in every master.** A lossless JXL has no checksum of
its own: a single bit changed on the disk decodes without an error, to other
pixels. Every JXL encoded from pixels now carries `jxlphoto-codesum`, a hash
of its picture data, and a JXL that does not match it is an error — never
decoded, replaced in place or taken as proof for a delete (dev16). Masters
written before have no record and are used as before.

**Deletes compare pixels.** Before a JPEG or PNG is deleted after a pixel
encode, its JXL is decoded and compared with it (dev15); the decoder deletes
a JXL only when the TIFF it wrote reads back with the same pixels (dev14); a
recompression that deletes or replaces in place compares each re-encode
(dev6). Every delete and every swap checks, right before it acts, that the
file it judged is still that file (dev6).

**What a conversion leaves out is said.** A lossy JPEG or PNG → JXL names,
per file, what its JXL does not hold (a comment, a phone's own segments,
Photoshop resources other than IPTC, images that are not previews; a PNG's
text or date chunks), and the encoder names a TIFF's layers, a Photoshop
block over 4 KB or DNG private data; `--delete-source` keeps such a source
(dev17). It also keeps a TIFF encoded above distance 0.1
(`MASTER_MAX_DISTANCE`, dev3): that JXL is written, but it is not an archive.

**"Cannot tell" is never "nothing there".** A JPEG archive held open by
another program for an instant, an XMP ExifTool cannot parse, a JXL header
nothing could read: each is kept or refused, never taken for a file without
a mark (dev4, dev5). Only a faithful copy proves a source archived: a reduced
decode (`--depth 8`, `--matrix`, `--basic`) or a JPEG archive no longer
deletes a TIFF's master, and an export is never written back over the JXL it
came from (dev7).

**The TIFF that comes back is the TIFF that went in.** Each page of a
multi-page TIFF keeps its own resolution, EXIF and XMP; the whole IPTC block
and numeric private tags travel in the master; a Capture One export comes
back with its preview page; every page comes back at its own bit depth
(dev9).

**Exports and lineage.** An 8-bit export with a colour conversion is
converted from 16 bits (more exact); a lossy JPEG → JXL keeps its IPTC fields
in the XMP and its encode record; a PNG follows its master's depth; a
recompression puts other programs' boxes back (dev10). A JPEG or PNG export
records its image data, and one edited since is not written over by a sync
(dev2).

**Ctrl+C, the wizard and the rest.** A Ctrl+C lets the files in progress
finish: the tools no longer receive it (dev2). The wizard says and sends what
the script does — the expert flags are checked by the script's own parser, a
delete set at the top of a script asks the HHMM, a new job follows the
scripts' effort, quality and distance, a folder-list row that stops goes on
to the next (dev8) — and `<` goes back one step in a New job (dev13).
`python jxl_photo.py setup` checks and fixes the tools on PATH (dev1, dev2).
A relative input works in every mode, a staging or temp folder inside the
input is refused, and the recompressor's output folder inside its input works
from the second run on (dev11, dev12). The D50 patch is off by default.

189 bugs fixed, #765–#953 (rounds 96–116,
[bug tracker](bug_tracking_since_v1.0.md)). What an existing command line
does differently: [upgrading](../upgrading.md#v2311-from-v2310-what-an-existing-command-line-does-differently)
— among them, do not recompress or re-encode with a version before 2.31.1
what this version wrote. The files earlier versions wrote wrong, how to find
and fix them: [known issues](../known_issues.md).

**Verification.** With libjxl 0.13.0: 5924 tests pass (4 skipped); the
real-photo battery passes all 194 checks, in folders named with Japanese
characters, `[ ]`, a space and `%`; photo-backup's contract test passes (34,
JP-1 to JP-24). Every round was checked by an independent review, and every
fix has a test that fails without it.

---

## v2.31.1-dev17

**Not published: a development version** (2026-12-08), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev17` in
its `xmpMM:History`. Since v2.31.1-dev16 — round 116 of the cross-review
fixes, what a conversion leaves out:

- A lossy JPEG → JXL (`--force-convert`) keeps the picture, the EXIF, the
  XMP, the profile and the IPTC. A JPEG that holds anything else in its
  header (a comment, JUMBF/C2PA, FLIR or GoPro data, a phone's own APP
  segments, Photoshop resources other than IPTC) is now named per file
  (`Not carried`) and never deleted for it; so is one whose MPF index lists
  an image that is not a preview (a stereo pair, a depth map), whose index
  cannot be read, or whose appended images are not smaller than the picture.
  A camera's MPO is deleted as before: each image its index lists must be a
  complete JPEG inside the file, smaller than the picture, with only padding
  around it -- except up to 512 bytes of a camera's own fill before a preview
  (a Panasonic TZ10 leaves 200), which pass unread. Three things in a header
  do not hold a JPEG back: a Photoshop resolution resource that says exactly
  what the EXIF says (resolution and units), an empty comment or `APP11`
  segment (at most 4 NUL bytes), and Photoshop's Save for Web block
  (`Ducky`) when it holds its quality setting and nothing else. A PNG with
  `pHYs`, `tIME`, text or private chunks, or data after its end, is named
  and kept the same way
  ([what is left out](../behavior_and_limitations.md#what-a-lossy-jpeg-or-png--jxl-leaves-out)).
  The lossless JPEG archive keeps every byte and is unchanged.
- The encoder names a TIFF's layers, SubIFD images, a Photoshop resources
  block over 4 KB and DNG private data in every run, once per file, and
  `--delete-source` keeps such a TIFF (the Photoshop block and the DNG data
  are new); a TIFF whose content could not be checked is kept too.
- A lossy JXL that keeps its source's profile as an ICC blob is compared
  after its decode is converted to that profile, instead of keeping the JPEG
  or PNG on every run.

---

## v2.31.1-dev16

**Not published: a development version** (2026-12-08), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev16` in
its `xmpMM:History`. Since v2.31.1-dev15 — round 115 of the cross-review
fixes, the master's integrity record:

- A lossless JXL has no checksum of its own: of 80 single bits flipped in a
  master's codestream, djxl decoded 77 with exit 0 and other pixels. The
  decoder then wrote a TIFF of the changed picture and, with
  `--delete-source`, deleted the master; the recompressor in place replaced
  it. Every JXL the encoder, the recompressor and the transcoder (a pixel
  encode, never a JPEG archive) write now carries `jxlphoto-codesum`, a
  hash of its codestream that metadata edits and the order of the boxes do
  not change. Before a JXL is decoded, replaced in place or taken as proof
  (`--delete-skipped`, adoption) the record is checked: one that names
  other picture data, or cannot be checked, is an `ERROR` ("its picture
  data does not match its integrity record (changed or damaged since, or
  the record is)") and nothing is decoded, replaced or deleted on its word;
  the Explorer thumbnail refresh and `--restamp-moved` leave such a master
  as it is. A JXL a version before v2.31.1 (or an editor that keeps the
  XMP) writes from such a master inherits its record and is refused the
  same way ([the way out](../messages.md#a-file-was-refused)). A JXL
  without the record
  (written before, by another program, with `--strip`) is used as before,
  and a line at the end of the run counts them
  ([limits](../behavior_and_limitations.md#a-jxl-changed-since-it-was-written-is-an-error-never-decoded-replaced-or-deleted-on-its-word)).
- A 16-bit PNG whose `sBIT` says 1 or 2 significant bits was compared with
  one step of tolerance, and at 1 bit any JXL passed: the tolerance now
  starts at 3 bits.

---

## v2.31.1-dev15

**Not published: a development version** (2026-12-07), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev15` in
its `xmpMM:History`. Since v2.31.1-dev14 — round 114 of the cross-review
fixes, damaged JPEGs and PNGs in the transcoder and the pixels before its
deletes:

- cjxl encodes a cut JPEG (the missing part grey) or a PNG with a changed
  byte (libpng only warns about the checksum) with exit 0, and the
  transcoder called it OK and, with `--delete-source`, deleted the source.
  Before a pixel encode (`--force-convert`; a JPEG at `--distance 0` is its
  own bytes and keeps its reconstruction proof) the source is now checked:
  a PNG's every chunk CRC and its image data inflated to exactly what its
  header asks for (standard library only); a JPEG's end marker, cjxl's
  strict JPEG parser and, with ImageMagick on the PATH, libjpeg's own read;
  a CMYK, 12-bit or arithmetic-coded JPEG by ImageMagick (without it, an
  error: it cannot be checked). A damage warning cjxl prints while it
  encodes is damage too. Damage is an `ERROR` ("the image is damaged or cut
  short", with the reason), nothing is written, the source stays, exit 1.
- Before a JPEG or PNG is deleted after a pixel encode, its JXL is decoded
  and compared with it, turned upright by its EXIF orientation: pixel-identical
  for a lossless JXL, the encoder's brightness and PSNR floors for a lossy one.
  Without numpy and imagecodecs, for a CMYK JPEG, or when cjxl keeps the
  profile as a lossy ICC blob (djxl returns linear sRGB), the source is kept
  with the reason (3 files of the 80 in the test set).
- A 16-bit PNG export deletes its JXL only when the PNG is whole (CRCs and
  image data), its image data is the one recorded when it was written, and
  its pixels are the JXL's (an animation frame by frame). Before, a PNG with
  `IEND` in its last 64 KB passed.
- After the review: a Motion Photo's video, a path of 260 characters or
  more, libjpeg's benign "Invalid SOS parameters" line and a 4:1:1 JPEG
  no longer make a sound JPEG an error; a PNG with `sBIT` is compared at
  its significant bits, an animated PNG frame by frame. Still refused
  though sound: zeros as padding before a JPEG's end marker, a
  progressive JPEG with a restart marker every row ("cannot be proven
  whole"), a PNG whose image data inflates to more than its header asks.
- Not detectable: a bit changed, or a few bytes removed, inside a JPEG's
  image data that every decoder accepts; without ImageMagick, zeros
  inside a JPEG's image data
  ([limits](../behavior_and_limitations.md#a-damaged-jpeg-or-png-is-an-error-never-converted-or-deleted)).

## v2.31.1-dev14

**Not published: a development version** (2026-12-07), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev14` in
its `xmpMM:History`. Since v2.31.1-dev13 — round 113 of the cross-review
fixes, damaged TIFFs at the encoder's input and the decoder's output:

- tifffile reads a TIFF whose strip is cut, empty or past the end of the file
  without an error: it fills what is missing with zeros and says so only in
  its log. A cut chain of pages gives fewer pages, also without an error. A
  reader of the toolkit's own (standard library only) now checks every TIFF
  before the encoder reads it: the chain of pages to its end, every strip or
  tile inside the file and as long as its rows need, every Deflate strip
  inflated whole (its Adler-32 checked), every JPEG strip with its start
  and end markers. A TIFF that fails is an `ERROR`
  ("the TIFF is damaged or cut short", with the reason), nothing is written
  for it, it is never deleted, and the run ends with exit 1. tifffile's own
  log lines while a page is read count as damage too, except the one about
  a text tag in another encoding (a Shift-JIS description). Measured on 160 real
  TIFFs: no false alarm, about 0.3 s a file.
- The decoder reads back the TIFF it wrote and compares its pixels with the
  decode it wrote from; it deletes the JXL only on a match recorded in the
  same run (before: the TIFF had to open and every page read, so a page
  filled with zeros passed).
- A float or 32-bit TIFF page is never called pixel-identical by the
  encoder's or the recompressor's check: the comparison refuses any sample
  type but 8 and 16 bits, so the source is kept.
- Not detectable: a changed byte inside an uncompressed, LZW, PackBits or
  JPEG strip (no checksum to fail) ([limits](../behavior_and_limitations.md#a-damaged-tiff-is-an-error-never-converted-or-deleted)).

## v2.31.1-dev13

**Not published: a development version** (2026-12-01), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev13` in
its `xmpMM:History`. Since v2.31.1-dev12 — round R8c of the fixes of the
2026-11-30 audit, one item:

- Modes 6/7 of the transcoder leave out a JPEG of a renamed
  `EXPORT_JPEG_FOLDER` whose JXL another file of the run also makes only
  when its content proves it is a recovered copy: it has the other file's
  very bytes (asked first: two reads), or its MD5 is that JXL's line in
  `checksums.md5`. dev12 decided by the name alone, so another photo of that
  name was left out without being archived (exit 0). Now such a file stays a
  source and the run stops on the duplicate output (exit 2, both files
  named), as dev11 did. Only the files that share an output are read: in a
  folder of recovered copies, every copy and its original on every run
  (measured on an SSD: 1 000 pairs of 0.5 MB JPEGs, 0.2 s by the name,
  2.4 s by the bytes), with a progress line every ten seconds.

R9: messages and tests (same version, no conversion changes): the
encoder's `--help`, a dozen log and wizard texts that named the wrong cause,
the `setup` (looks again after a write, no backup left by a failed write,
quotes in PATH entries, an empty value refused in both scopes), a WARNING for
a temp folder of 233-260 characters when ImageMagick is on the PATH, and
tests that no longer fail on older Pythons or under load (#916-#931). The wizard's
file count shows its progress while the transcoder proves recovered copies (#932).

Wizard (same version, no conversion changes): `<` alone at any question of a
New job (menus 1 and 4) goes back one step — at a page's first question to the
previous page that asked something, at a later one to the start of the same
page (inside `[D]`, Auto Mode or a folder list's questions: back to the mode
list, with nothing of them kept). Each page starts again from a copy of the job
taken when it was entered, so no answer of the abandoned path reaches the job.
On the review `[<]` is the previous step and `[b]` still the mode step; inside
one of its questions `<` cancels that question. Elsewhere, and while a job
runs (the HHMM, "delete already-converted originals anyway?"), `<` is refused.
No command line changes. A `[D]` left after a dry run (`[d]`, then back)
leaves nothing in its task's memory: the next `[D]` of the task starts from
its last real `[D]` job, or from the scripts' settings (#933).

## v2.31.1-dev12

**Not published: a development version** (2026-12-01), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev12` in
its `xmpMM:History`. Since v2.31.1-dev11 — round R8b of the fixes of the
2026-11-30 audit: paths, the tools' own folders, small exit codes, the
wizard. No gate and no overwrite refusal changes:

- The input and output folders are made absolute right after the command
  line is read. A run started from inside the export folder with a relative
  input (`"TIFF16 [a]" --mode 6`) finds its files (it found none, exit 0),
  and a relative input with a file named `#…`, `-…` or ` …` converts. The
  marks written are the same as with an absolute path.
- A temp folder of 233–260 characters no longer fails every decode that asks
  djxl for the colour profile.
- A folder whose name ends in a space or a dot is named in one WARNING: its
  files are not seen (Windows cannot open such a name).
- Modes 6/7 of the transcoder leave out the recovered JPEGs of a renamed
  `EXPORT_JPEG_FOLDER` (set in the script or the settings file: from the
  third auto run on, every run ended with exit 2) — file by file, only the
  ones whose JXL another file of the run also makes, so a setup where that
  folder is your own JPEG folder still archives it —, and modes
  1/3 the renamed `CONVERT_OUTPUT_FOLDER`; the decoder's modes 6/7 skip the
  recompressor's renamed `CONVERTED_JXL_FOLDER` and `JXL_FOLDER_NAME`.
- The transcoder's `--workers 0` exits 2 with the usage, like the others.
- The decoder's summary says `Refused (N): original TIFFs without this tool's
  marker`; the exit code stays 0.
- A Ctrl+C during the planning leaves a line in the log.
- The wizard refuses `--on-downgrade ask` (and the other three) typed in the
  expert flags, and a distance, effort or quality chosen in Settings stays
  chosen when it equals the wrapper's old default.
- A grey export's rebuilt thumbnail page no longer warns at every decode (it
  keeps its values, as before).

For upgrading.md at the release:

- The transcoder's `--workers 0` (or less) exits 2 instead of 1.

## v2.31.1-dev11

**Not published: a development version** (2026-12-01), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev11` in
its `xmpMM:History`. Since v2.31.1-dev10 — round R8a of the fixes of the
2026-11-30 audit: gates, deletes, overwrites and what photo-backup reads:

- A TIFF the encoder cannot read (no readable page) is an ERROR: the run
  counts it and ends with exit 1 (it was a warning and exit 0). Its JXL is
  still never written; a dry run still ends with 0.
- `--serve` refuses `--auto-repair-jbrd` and `AUTO_REPAIR_JBRD = True`, and a
  refusal the transcoder prints ("ERROR: ...") is now the job's `error` and is
  in the log.
- The recompressor with an output folder of free name inside its input
  (`<lib> "<lib>\small copies" --mode 2`) runs again from the second run on:
  a file there whose marks prove it is the copy of one of the run's masters
  (same `jxlphoto-src`, the master's encode record plus a later encode, or
  the same record and `srcsum` for a verbatim copy) is not taken as a source.
  All or nothing: one file there that the marks do not prove and none is
  taken out — the run is refused as before (exit 2), now naming that file
  and the reason.
- An in-place recompression with one file whose marks cannot be read holds
  that file and the multi-page groups of its folder that cannot be proven
  complete — no longer every in-place file of the run; the log names it.
- A file or folder named "truncated", "error reading", "empty xmp" or
  "[minor]…" is no longer taken for ExifTool's message about it (a TIFF
  without XMP so named was an error at every run); "[minor]" counts only at
  the start of a message. A PNG cut inside a metadata chunk ("Corrupted PNG
  image") is "cannot tell", never "no mark". A lossless cjxl retries without
  the ICC profile only when its PNG reader really refused it.
- A staging folder or `TEMP_DIR` inside the input folder is refused at the
  start (exit 2). `--clean-staging` removes only names that start with a real
  uuid4, by their newest date; the leftover temps of an output are removed
  only once older than `_STAGING_MIN_AGE_SECONDS` (another run's live temp
  stayed exposed). A move out of staging cut by an unexpected error is undone.
- A second Ctrl+C that comes while a worker is between two tools starts no
  tool: the run ends at once.
- The JPEG recovery passes `--output_format=jpeg` to djxl 0.11 too; a
  `checksums.md5` made by `md5sum` (the line for a `.jxl` is the MD5 of the
  `.jxl` itself) is read as no line, with a warning, instead of failing every
  file; `--resize-*`/`--sharpen` on a JPEG/PNG → JXL run no longer makes every
  file already archived an error.
- `ON_UNKNOWN`, `ON_REGENERATION`, `JBRD_POLICY` and `KEEP_SMALLER` are
  safety settings: the settings file no longer sets them (the log says it
  ignored them).
- The rewrites of a JXL's boxes go through a temp file and a rename: a run
  killed during one leaves the old file or the new one, never part of one.

For upgrading.md at the release:

- A TIFF with no readable page makes the encoder exit 1 (it was 0 with a
  warning). photo-backup already takes it as a failed conversion.
- `ON_UNKNOWN`, `ON_REGENERATION`, `JBRD_POLICY` and `KEEP_SMALLER` in the
  settings file are ignored (a warning in the log): set them at the top of
  `jxl_recompressor.py` or with their flags.
- A staging folder (`--staging`, `TEMP2_DIR`) or `TEMP_DIR` inside the input
  folder is refused (exit 2): pick a folder outside it.
- The recompressor's output folder inside the input (mode 2, a free name)
  works again from the second run on when the marks prove each file there is
  a copy (this corrects the dev7 line: it no longer always ends with exit 2).

## v2.31.1-dev10

**Not published: a development version** (2026-11-30), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev10` in
its `xmpMM:History`. Since v2.31.1-dev9 — the seventh round of fixes of the
2026-11-30 audit, the exports of the transcoder and the lineage of the
recompressor:

- An 8-bit JPEG or PNG with a colour conversion (`--to-srgb`,
  `--icc-profile`) is converted from a 16-bit decode and rounded at the end
  (it was converted from an 8-bit decode in the master's space: a ProPhoto
  master's sRGB export came out up to 23 levels off). Exports already made are
  not remade.
- A lossy JPEG → JXL copies the IPTC fields its XMP lacks (caption, keywords,
  author…) into the XMP, as the encoder does for a TIFF, and its History entry
  ends with the encode record (`gen=1 | cjxl d= e=`). The recompressor counts
  an older such JXL, which has no record, as one generation of unknown
  distance.
- An upright output (a PNG, an upright JPEG, a recompression, a TIFF) of a
  photo turned by its EXIF Orientation no longer carries the EXIF thumbnail
  lying down, and its EXIF width and height follow the upright image.
- A caption that starts like an encode record ("cjxl d=1 e=7 was my export
  setting") is the user's text and is kept as it is; a distance below 0.0001
  is recorded without an exponent; `dc:Relation` values come back as the text
  they were ("1.50", "True").
- A derivative of an animated JXL is refused (it kept the first frame). A grey
  master's derivative is labelled `grey`, keeps its grey profile and is not
  remade on every run; a PNG made by ImageMagick has no date chunks.
- A PNG export follows its master's depth when `--bit-depth` is not given (8
  bits for an 8-bit master, `PNG_DEFAULT_BIT_DEPTH` the ceiling); the wizard
  sends a depth only when one is chosen. A PNG derivative's recipe records its
  depth (`/b8`, `/b16`) and an upright JPEG's `/upright`.
- A recompression puts the boxes of other programs back into the new file;
  the ones that describe the old codestream (`jbrd`, `jhgm`, `jumb`, `jxli`)
  are left out with a warning each, and a derivative takes none.

For upgrading.md at the release:

- A PNG decoded without `--bit-depth` follows its master's depth: an 8-bit
  master gives an 8-bit PNG (it was 16-bit), and with `--delete-source` such a
  JXL is kept (an 8-bit PNG never deletes, #600); type `--bit-depth 16` for
  the old result. A wizard job saved with a PNG depth keeps sending it.
- 8-bit exports with a colour conversion come out different from the old ones
  (more exact); the old ones are not remade by a sync.
- A grey master's new derivatives are labelled `grey` instead of the target's
  name; existing ones are kept.

## v2.31.1-dev9

**Not published: a development version** (2026-11-30), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev9` in
its `xmpMM:History`. Since v2.31.1-dev8 — the sixth round of fixes of the
2026-11-30 audit, TIFF ↔ JXL fidelity (encoder, decoder, the common module):

- Each page of a multi-page TIFF comes back with its own resolution,
  orientation, page number and chromaticities; a resolution without a unit
  comes back in inches. Each page's master gets its own page's EXIF and XMP
  (a TIFF of one page is archived exactly as before).
- `InteropIndex`, `InteropVersion` and `CompressedBitsPerPixel` reach the
  master and come back; in a folder with `%`, Adobe Camera Raw's IFD0 tags no
  longer overwrite the camera's EXIF tags of the same name.
- The whole IPTC block travels in the master, whatever its size; numeric
  private TIFF tags that ExifTool does not copy by itself travel too, with
  their byte order; a tag that points elsewhere in the file is left out and
  named.
- A Capture One export's preview page, which the encoder leaves out, is
  recorded on the master and rebuilt by the decoder from the image (same size
  and role, in sRGB without a profile as Capture One's is; not the original's
  bytes).
- `--matrix` refuses a master djxl does not decode into the linear space it
  asks for (a lossless one); `--target-icc` without `--matrix` stops with exit
  2. A grey TIFF with extra channels is refused instead of archived as RGB; a
  lossless encode whose ICC profile the PNG reader refuses is encoded again
  with the profile kept in XMP only.
- The decoder's `DEPTH_POLICY` default is `preserve_original`: every page
  comes back at the depth it had.

For upgrading.md at the release:

- The decoder's default depth policy is `preserve_original` (was
  `preserve_thumbnails`): an 8-bit page that is not a thumbnail now comes back
  8-bit. A preset that saved `last_depth_policy` keeps its value.
- `--target-icc` without `--matrix` is a usage error (exit 2); it was ignored
  with a warning.
- `--matrix` on a lossless master is an error for the file (no TIFF); it gave
  a TIFF about a stop darker.
- A Capture One export archived from now on comes back with its preview page
  rebuilt (two pages, as the original) and without the decoder's own JPEG
  preview, which only a TIFF of one page gets; masters written before come
  back with one page and that preview, as before.
- The whole IPTC block is kept, whatever its size; the end-of-run line about
  Photoshop blocks left out is a WARNING now.

## v2.31.1-dev8

**Not published: a development version** (2026-11-30), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev8` in
its `xmpMM:History`. Since v2.31.1-dev7 — the fifth round of fixes of the
2026-11-30 audit, all in the wizard (`jxl_photo.py`); the scripts convert as
before:

- What the wizard shows, asks and sends is what the script does: a word
  without `--` in the expert flags (it became the output folder), a
  maintenance flag there (menus 5–8) and a value the script refuses are
  stopped before the HHMM; `--flag="a b"` keeps its spaces; the review says
  when a JXL → JXL job replaces its sources in place, and the HHMM names
  what the task deletes.
- `DELETE_SOURCE = True` at the top of a script is a delete like `[D]`
  (HHMM, the review's line, an unattended preset refused), and a derivative
  set there (`OUTPUT_ICC`, `RESIZE_MODE`, `SHARPEN`) is refused in place
  before the HHMM.
- An adoption without the scan is for that run only: never saved with the
  last job, a preset or a task's memory.
- A new job takes the scripts' effort, JPEG quality and TIFF → JXL distance
  unless chosen in Settings; a saved job whose conversion does not belong to
  its direction is refused; `ask` is no longer offered for the
  recompressor's policies.
- The settings file: read with a BOM, set aside when it cannot be read, two
  windows keep each other's presets, "Reset all settings" keeps a `.bak`.
- Manifests: a row that stops with exit 2 is that row's error and the next
  rows run; a column named twice, a value under no column or a `RenameFrom`
  without `RenameTo` refuse the file; Destination = Source is not passed in
  modes 1/3–8.
- Auto Mode recommends mode 1 only with files in the folder itself, never an
  in-place mode for JXL → JXL, and its preview shows the real destination;
  a run with nothing to convert says so. Every folder question takes a
  pasted path with quotes, `%VAR%` and `~`. Menu 6 runs a dry run first by
  default.

For upgrading.md at the release:

- A new wizard job uses the scripts' `CJXL_EFFORT`, `JPEG_DEFAULT_QUALITY`
  and `CJXL_DISTANCE` (script or overlay) unless a value was chosen in
  Settings → 1; a settings file that holds exactly 7 / 95 / 0.1 reads as "not
  chosen". With unedited scripts the numbers are the same.
- `DELETE_SOURCE = True` edited at the top of a script now asks the HHMM in
  the wizard, and `--run-preset` refuses such a job unattended.
- A preset saved with `--no-adopt-scan` runs WITH the scan.
- A manifest row whose script exits 2 no longer stops the rows after it.
- Menu 6 (Explorer thumbnails) runs a dry run unless you answer `n`.

## v2.31.1-dev7

**Not published: a development version** (2026-11-30), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev7` in
its `xmpMM:History`. Since v2.31.1-dev6 — the fourth round of fixes of the
2026-11-30 audit; rare cases, each needs an unusual combination of options
or files:

- The encoder's `--provenance adopt` never takes a lossless JPEG archive for
  a TIFF's master, never writes into one, and an output it adopts is
  compared at `ADOPT_MIN_PSNR` (35 dB) by the delete gate too, with or
  without `--no-adopt-scan`.
- A TIFF the decoder writes that is not a full copy of its JXL (`--depth 8`,
  `--matrix`, `--basic`, an approximated scanner profile) says so
  (`jxlphoto-reduced`), and a later `--delete-skipped` keeps the JXL — also
  behind such TIFFs written by earlier versions. A run that deletes never
  replaces an original TIFF, even with `--overwrite`; replacing a decode
  edited since is said per file and at the end of the run.
- The transcoder never writes an export back over the JXL it came from, or
  over another program's JXL without `--overwrite`; a JPEG archive is judged
  by its checksum line before any marker; one without a line is refused when
  it cannot be rebuilt to compare; a JPEG named `.png` keeps its gain map;
  a 16-bit PNG never deletes a page of a multi-page TIFF or a scan with
  infrared; auto mode run again over its own output writes nothing new.
- The recompressor stops (exit 2) before writing when an output would land
  on another source of the same run.
- The recompressor's check of the outputs already there (`--delete-skipped`)
  runs in parallel.

For upgrading.md at the release:

- A JPEG/PNG → JXL re-encode (`--force-convert`, auto's PNGs) no longer
  writes over a JXL that carries no `jxlphoto-src` unless `--overwrite` is
  typed (`--sync` alone refuses it), and never over the JXL its source was
  exported from.
- The decoder's `--overwrite --delete-source` no longer replaces a TIFF
  without its own marker (an original master): it is refused and the JXL
  kept.
- An output adopted by `--provenance adopt` (also with `--no-adopt-scan`) is
  compared at 35 dB before its TIFF is deleted.
- An auto-mode transcoder run with `--delete-source` aborts (exit 2) when a
  JPEG/PNG would write over a JXL it leaves untouched, as it does without
  the delete.
- The recompressor with an output folder inside the input tree (mode 2, a
  folder named on the command line): a second run stops with exit 2 once
  that folder holds the first run's outputs, where it used to skip them.
  Keep such an output folder outside the input.

## v2.31.1-dev6

**Not published: a development version** (2026-11-30), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev6` in
its `xmpMM:History`. Since v2.31.1-dev5 — the third round of fixes of the
2026-11-30 audit; rare cases, each needs a file changed by someone else
during a run, or a failing disk:

- Every delete asks again, right before it acts, whether the file it judged
  is still that file: the recompressor checks the source and its output
  again before each delete (a multi-page document's pages all before the
  first), the decoder checks that the TIFF it wrote is still that TIFF, and
  the encoder's `--provenance adopt` stamps the TIFF as it was when it was
  compared — a TIFF changed during the confirmation is kept, its master
  left without a stamp.
- The transcoder no longer archives a JPEG edited during the run over the
  archive of its previous version: that file is refused and the run ends
  with an error; the next run judges the new version.
- A move out of staging tries a rename first; when the rename fails (another
  drive, or a share of the same disk) the copy is compared with the staged
  file in every run — set `VERIFY_STAGING_COPY = False` to skip that in runs
  that do not delete; a run that deletes always compares. A file that
  appears at the output name during the copy is never replaced.
- The recompressor's `VERIFY_ROUNDTRIP` is on and works as the encoder's: a
  run that deletes its sources or replaces them in place decodes each
  re-encode and compares it with its source first. A copy to another folder
  without a delete is not checked; `--verify-roundtrip` still checks every
  re-encode.
- In place, group markers that could not be read replace no file (they used
  to be replaced page by page); and a delete gate that refuses a whole run
  ends it with exit 1.
- `--repair-jbrd` writes the `checksums.md5` lines before it replaces the
  file; a line that cannot be written leaves the file as it was (repaired
  by the next run).
- The Ctrl+C line says what happens: no new file starts and nothing is
  deleted from then on, and the files in progress finish — an in-place
  replacement in progress completes its swap.

For upgrading.md at the release:

- A recompression that deletes its sources or replaces them in place now
  decodes and compares each re-encode (`VERIFY_ROUNDTRIP`, on): slower, and
  it needs djxl, numpy and imagecodecs (exit 2 before any file without
  them).
- A delete gate that refuses a whole run (group markers that could not be
  read) makes the run exit 1.
- A move out of staging to another drive reads the copy back in every run
  (`VERIFY_STAGING_COPY`, on; can be turned off for runs that do not
  delete).

## v2.31.1-dev5

**Not published: a development version** (2026-11-30), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev5` in
its `xmpMM:History`. Since v2.31.1-dev4 — the second round of fixes of the
2026-11-30 audit; rare cases, each needs a damaged file or an unusual moment:

- A file whose XMP packet ExifTool cannot parse (one damaged byte is enough)
  is "cannot tell" everywhere, never "no marker": every overwrite guard
  refuses to write over it, the recompressor leaves it as it is and counts
  an error, the decoder keeps the JXLs of a page group that holds one, and
  a 16-bit PNG export with `--delete-source` keeps such a master. A JPEG or
  PNG export of it is an error instead of a file without its XMP.
- A TIFF whose XMP packet is cut short is an error of the encoder (its
  master came out "OK" without the XMP, and `--delete-source` deleted the
  TIFF); so is a failed read of the TIFF's XMP fields.
- The cautious ICC test no longer caches "skip" when cjxl could not write
  its test file (a full temp disk): the profile is tested again at the next
  file. The cache's test generation is `t=4`, so each profile is tested
  once more.
- The decoder's page-group reader keeps a page that got no answer from
  ExifTool out of any delete.
- A version probe of cjxl/djxl that failed is tried again at the next call
  (in `--serve`, at the next job) instead of for the whole process.

For upgrading.md at the release:

- A JXL whose XMP ExifTool cannot parse now stops a run that would write
  over it, delete it or recompress it (exit 1 for that file); repair or
  replace the file. Masters made from TIFFs with a damaged XMP packet:
  see `docs/known_issues.md`.
- The ICC test cache is refreshed once (generation `t=4`).

## v2.31.1-dev4

**Not published: a development version** (2026-11-30), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev4` in
its `xmpMM:History`. Since v2.31.1-dev3 — the first round of fixes of the
2026-11-30 audit; rare cases, each needs an unusual moment or setup:

- A lossless JPEG archive (jbrd) whose box could not be read for an instant
  (another program holding the file) is no longer taken for an ordinary JXL:
  the recompressor leaves it as it is and counts an error (it was
  re-encoded lossy in place), the encoder's overwrite guard refuses to write
  over it, the transcoder's convert path at distance 0 makes it an error of
  the file (it wrote metadata inside the archive), and auto mode no longer
  decodes it by its pixels into the recovery's folder.
- Without a jxlinfo answer (not installed, or failing), the delete gates of
  the decoder and of the transcoder's 16-bit PNG read the JXL's header in
  Python: a float JXL, one with extra channels or an animation is kept;
  when neither can tell, the JXL is kept. An ordinary 16-bit master is
  still deleted. A failing jxlinfo is said once per run.
- The decoder's `--delete-skipped` keeps the JXLs of a TIFF that carries no
  pixel record (decoded before v2.8.1): nothing proves it was not edited.
  Decode it again with `--overwrite` to delete them.
- A PNG export retouched and saved by ImageMagick (its XMP moved to a
  zTXt chunk) is recognised as edited and no longer written over by
  `--sync`.
- The recompressor's keep-smaller copy that fails half-way (a full disk) is
  an error of the file, not a truncated output counted as done.
- Two readers of the codestream boxes answer "cannot tell" for a file cut
  right after a jxlp box (a hardening; no file was affected).

For upgrading.md at the release:

- The decoder's `--delete-skipped` keeps the JXLs whose existing TIFF has no
  pixel record (decoded before v2.8.1); decode those again with
  `--overwrite` to let a later run delete the JXLs.
- Without jxlinfo, a delete gate that cannot read a JXL's header keeps the
  JXL (before: deleted).
- A recompressor run counts a JXL whose jbrd box could not be read as an
  error (exit 1) instead of planning it.

## v2.31.1-dev3

**Not published: a development version** (2026-11-28), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev3` in
its `xmpMM:History`. Since v2.31.1-dev2:

- Above a distance, a JXL is not an archive of its TIFF: a new setting at the
  top of `jxl_tiff_encoder.py`, `MASTER_MAX_DISTANCE = 0.1` (the shipped
  `--distance`; colour grain stays identical only up to d=0.1), and
  `--delete-source` never deletes a TIFF encoded above it. The JXL is written
  as before (same markers, same encode record); the TIFF is kept with a
  `KEEP source` warning that names the setting, a warning at the start of the
  run and one line at the end. Never an error, and the exit code is the same.
  `None` = no limit (the behaviour before).
- Each TIFF is judged by its own class's distance (`--distance`,
  `--scan-distance`, `--eight-bit-distance`): in a run at `--distance 1` the
  film scans, lossless by default, are still deleted.
- `--delete-skipped` judges an existing output by the distance its own encode
  record names — the highest `cjxl d=` of its whole chain, every History
  entry included (a d=1 master recompressed in place at 0.05, or lossless
  with `--encode-tag off`, is still a d=1 image), not the run's: above the
  limit, or a record that cannot be read or does not parse, keeps the TIFF;
  an output with no record anywhere keeps it unless it is lossless. A dry run's `--delete-skipped`
  preview says so.
- `--verify-roundtrip` typed with `--delete-source` still checks the pages of
  a TIFF the limit keeps, as without `--delete-source` (before each takes its
  final name; a page that fails is an error and gets no JXL).
- The wizard notes, before the HHMM token of a TIFF → JXL deleting run, which
  TIFFs the encoder will keep for that reason (the encoder's own setting, and
  the distances of the expert flags).
- `MASTER_MAX_DISTANCE` is a safety setting: never taken from the settings
  overlay, and there is no flag for it. A value that is not a number from 0
  to 25 (or `None`) stops the run (exit 2) before any file.

---

## v2.31.1-dev2

**Not published: a development version** (2026-11-27), tagged in git with
no GitHub release and no exe. Every file it writes records `2.31.1-dev2` in
its `xmpMM:History`. Since v2.31.1-dev1:

- A Ctrl+C really lets the files in progress finish (#767): cjxl, djxl,
  ImageMagick and ExifTool no longer receive the console's Ctrl+C (each is
  started in a process group of its own, ExifTool also in a hidden console
  of its own), so the files in progress end OK instead of as errors; a
  second Ctrl+C still stops at once (the script ends its tools itself, and
  the script hears it within a quarter of a second, also while it waits for
  a file: no file starts after the first press). In
  the wizard, the first Ctrl+C lets the running script finish its files and
  print its summary, a second one stops it, a third ends it at once.
  Ctrl+Break, or closing the window, still stops everything at once.
- A JPEG/PNG the JPEG transcoder exports from a JXL records its image data
  (`jxlphoto-pixsum:c1:<md5>`, #768): a later `--sync` or a changed recipe
  no longer writes over an export edited since — that file is refused, an
  error, as the decoder does for an edited TIFF. `--overwrite` replaces it,
  with a warning for each one and a list at the end (`--overwrite --dry-run`
  names them). An export cut by a crash or a copy that stopped is refused
  too, named as damaged, not edited. A metadata-only edit
  (caption, keywords) is not an edit; exports made by older versions carry
  no record and are judged as before. A dry run names an export it cannot
  check without ExifTool (its XMP in extended segments).
- JPEG archives: a run stopped by force while it was writing `checksums.md5`
  no longer makes the next run wait 30 s per file and keep its sources for
  two minutes (#769).
- `python jxl_photo.py setup` says what Windows really starts: a `.cmd`/`.bat`
  shim the scripts cannot start is `NOT_AN_EXE`, and a copy next to
  `python.exe` or in the current folder, which runs before anything on
  PATH, is reported.

---

## v2.31.1-dev1

**Not published: a development version** (2026-11-27), tagged in git with
no GitHub release and no exe. It is the code that runs from the repository
and the owner's local copy until the next release, and every file it writes
records `2.31.1-dev1` in its `xmpMM:History`, so that file can be told apart
from one written by v2.31.0. Since v2.31.0:

- The wizard's manifest table counts OK and ovw for the JPEG XL recompressor
  as it does for the other scripts: ovw is the part of OK written over an
  existing file (#765; a `--overwrite` run showed `OK 0`).
- `python jxl_photo.py setup`: checks that cjxl, djxl, ExifTool and
  ImageMagick are found on PATH and the Python packages are installed, and
  offers to fix what is missing (`--check` only reads).
- On Python 3.13 and newer, each cjxl call of the encoder no longer starts
  a thread to hand over the image (#766): the toolkit writes the input
  itself, as Python did up to 3.12. Under exhausted memory such a thread
  could hang the run. The files written are the same, byte for byte
  (compared with v2.31.0's code on real photos).
- The wizard's update check reads a development version (`-devN`) as coming
  before its release.

---

## v2.31.0

**Released 2026-11-23**, the stable release after [v2.30.2](#v2302). It holds
everything of the eight test releases — [rc1](#v2310-rc1) to [rc8](#v2310-rc8),
whose technical notes follow — and its code is rc8's, with the version number
only. Against v2.30.2:

**Faster, with the same files.**
- ExifTool stays open for the whole run (`EXIFTOOL_STAY_OPEN`), and the decoder
  writes a TIFF's metadata in one pass: archiving, decoding and deleting runs
  18–22 % faster (rc3).
- sRGB copies (`--output-icc`) are converted in Python and handed to cjxl in
  memory: 8–38 % faster depending on the temp folder's disk (rc2).
- Plain JXL → JXL recompression 15 % faster (rc6); cjxl's threads shared among
  the encodes running at once, and the Explorer thumbnail made from the image
  already in memory (rc5); the checks before a delete run in parallel (rc3).
- Measured on the owner's own photos (below), the same 25 photos: encode 24 →
  18 s, decode 18 → 12 s, sRGB copies 28 → 20 s.

**New.**
- `--serve` (TIFF encoder and decoder, JPEG transcoder): one process converts
  many files, one JSON line each, for programs that convert file by file such
  as photo-backup (rc3).
- `--verify-roundtrip` without `--delete-source` checks every page before it
  takes its final name (rc1).
- The failed files are listed again at the end of a run, and a tool's error
  message is one line with its whole cause (rc3, rc4).
- [Known issues](../known_issues.md): the bugs that changed files earlier versions
  wrote, how to find those files and what to do (rc3).

**Exact metadata.** EXIF values are copied exactly, never through their printed
form (#684: a lens's MaxApertureValue of f/2.83 used to become f/2.8); each page
of a multi-page TIFF keeps its own EXIF (#696); private TIFF tags from 65000 up
come back (#698); a caption with `|` keeps it (#697).

**Film scans.** VueScan's RGB + infrared scans no longer have their infrared
taken for transparency (#729); a grey colour profile is really tested before a
lossy encode (#731); no copy of a SilverFast scan's infrared page (#730); a
scan's infrared never colours a copy or its thumbnail (#695, #700, #714).

**Deletes, hardened** (rounds 92–95). A colour-converted or resized JPEG/PNG
never deletes its master; a JPEG archive is deleted only when its JPEG matched
the checksum, and never by a decode of its pixels; a 16-bit PNG export keeps a
master that carries its TIFF's tags; `--provenance adopt` is stricter; a Motion
Photo, a JXL with extra channels, a copy out of staging that changed, a profile
or a mark ExifTool could not read keep their source; multi-page documents stay
whole after a Ctrl+C or a page held open; and Ctrl+C finishes the files in
progress and deletes nothing more (#702).

**Refused at the start.** A temp folder with `%` in its path (#687), and a TMP of
261 characters or more: on Windows such a process hangs when it starts any
program (#689).

**The wizard.** Each task remembers its own values (#704, #705); settings changed
in the wizard reach the next job (#716); a manifest's answers reach every row
(#712) and a missing Source stops only its row (#724); every in-place layout is
recognised (#759), and a run the scripts would refuse is refused before the HHMM
token (#756).

81 bugs fixed, #684–#764 (rounds 90–95, [bug tracker](bug_tracking_since_v1.0.md)).
What to check when upgrading: [upgrading](../upgrading.md) — `--verify-roundtrip`
without a delete now checks, a temp folder with `%` is refused, and some runs
keep files they used to delete; the files earlier versions wrote wrong, how to
find and fix them: [known issues](../known_issues.md).

**Verification.** With libjxl 0.13.0: 4598 tests pass (1 skipped); the
real-photo battery passes all 183 checks, in folders named with Japanese
characters, `[ ]`, a space and `%`. A round trip on the owner's own photos,
v2.30.2 against v2.31.0 on the same copies (25 exports with their real masters,
from cameras of 2008–2026; 10 film scans and odd TIFFs; 17 JPEGs; the photo
archive only read): every encode wrote the same codestream (60 of 60); the real
masters decode to identical pixels; the lossless round trip gives back the
original pixels and colour profile (25 of 25); the JPEG archives are
byte-identical and rebuild each JPEG bit for bit (17 of 17). The differences are
the intended ones: the History, the exact EXIF values (the camera's
MaxApertureValue survives a round trip, 4 of 4), the TIFF's layout, the
Explorer thumbnail made from memory, and sRGB copies converted in Python (at
most 1 in 65535 from v2.30.2's, measured lossless). photo-backup's contract test
passes (33, JP-1 to JP-24).

## v2.31.0-rc8

**Released 2026-11-23, the eighth test release (pre-release) of v2.31.0**,
superseded by [v2.31.0](#v2310) the same day; the last stable release was
[v2.30.2](#v2302). Everything in
[v2.31.0-rc7](#v2310-rc7) is in it. The fixes of a sweep of rc7 by sibling
rules — a proof one script or one direction requires and its twin does not
(Fable, with four helpers, every finding reproduced in hostile folders before
it was cited): 19 bugs, #746–#764, each fixed with a test that fails on rc7.
The sweep found no regression of rc7. What to check is in
[upgrading](../upgrading.md); the files written wrong before, how to find them
and what to do, in [known issues](../known_issues.md).

**Deleting: kept in more cases.**
- **A profile that could not be read is not "no profile" (#746).** A "skip"
  master keeps its real profile in XMP only. When the decoder's read of it
  failed (ExifTool killed, a timeout), the TIFF came out without an ICC tag,
  the run said OK, and `--delete-source` deleted the JXL — the profile's only
  copy. The read raises now: the group is an error and its JXLs are kept.
- **An export the run did not write never deletes its master (#747).** With
  `--delete-skipped`, a 16-bit PNG export already there (skipped) proved its
  master's deletion by the master's marks it carries — also when the user had
  retouched it since. Only an export this run writes deletes its master now;
  a skipped one keeps it, said per file. (A JPEG or an 8-bit PNG never
  deleted its JXL, #600.)
- **Motion Photos and other data after the picture (#748).** A lossy JPEG →
  JXL encodes the JPEG's first image only. #641 kept a JPEG with an HDR gain
  map; a Motion Photo (the video after the picture, `MotionPhoto` or
  `MicroVideo` in its XMP) and any other data after the picture that no MPF
  index explains were deleted with the JPEG. Such a JPEG is kept now, each
  encode says so, and the JXL no longer carries the XMP that announced the
  video. Complete JPEG images after the picture — a camera's previews without
  an MPF index, as an Olympus writes — stay copies of the picture, as an
  MPO's are (the owner's call); a CRLF or a doubled EOI is fill, and
  `MotionPhoto="0"` is no video. A Samsung trailer (`SEFT`) keeps its JPEG,
  said per file: fail closed. The lossless archive (jbrd) holds the whole file and is not judged.
- **A copy out of staging is compared before a delete (#749).** A move to
  another drive is a copy, and only the recompressor's in-place swap checked
  it (#572): after a copy that changed bytes without an error (an antivirus, a
  failing USB bridge), the encoder, the decoder and the transcoder deleted
  their source on a check made on the staged file. In a run that deletes, a
  copy to another volume is compared with the staged file — size and MD5 —
  before the staged file goes and before it replaces anything. One volume: a
  rename, nothing to compare; no delete: as before.
- **A JXL with more extra channels than one alpha (#750).** Another program's
  RGB + alpha + depth (or a spot colour) was decoded to a TIFF or a 16-bit
  PNG holding the colour and one alpha, and deleted. Its channels (jxlinfo:
  `RGB+Alpha+Depth`) make it "not a full copy" now; the toolkit's own RGB +
  infrared masters read `RGB+Alpha` and are not concerned.
- **A failed read of the source's marks (#753).** The read that gives an
  output its `jxlphoto-origin` (JP-17's class mark; the hidden generation
  `--on-regeneration` counts) failing gave an output without it, and the run
  deleted the only file the mark can come from. Each such file is named in a
  warning, and a deleting run keeps it (encoder, transcoder, recompressor); an
  empty answer from ExifTool is "cannot tell" too. In place, replacing the
  source is deleting it: such a file, or a group holding one, is not
  replaced.

**Multi-page groups stay whole.**
- **A Ctrl+C in the recompressor's deletes (#751).** Its delete gate ran
  after the Ctrl+C block: a press during the deletes raised between two
  deletes of a group, and every later run kept the other pages for good ("only
  2 of the 3 pages ... are in this run"). The gate runs inside the block, as
  in the other scripts, and a group's deletes run with Ctrl+C held, as in the
  decoder (#762): a press during them waits until the group is done. After
  one press, the gate starts no more round-trip checks.
- **In place, all pages or none (#752).** A group was swapped page by page
  with nothing to undo: a page open in a viewer kept its original while its
  siblings were replaced, one document in two generations, held so by every
  later run. Each original keeps a second name while the group is replaced
  — a hard link, `<name>.<id>.jxlphoto-swap`, so the page's own name never
  goes missing —, Ctrl+C waits until the group is done, and any failure puts
  every original back; every page is checked right before the swap, and the
  second names are removed at the end. A run killed in that instant leaves
  one: the next run removes it when it is a second name of the same file, and
  names it otherwise (the review of the fixes, M1).
- **Two Ctrl+C in the decoder's deletes (#762).** A second press raised
  between two deletes of one group (page 0 gone, pages 1–2 left), and every
  later deleting run refused the group. A press during a group's deletes now
  waits until the group is done; then a first one stops the run as before and
  a second one raises.

**Runs that stopped.**
- **Long output paths in the transcoder (#754).** Its ImageMagick route —
  resize, sharpening, colour conversion, a JPEG turned back to its original
  orientation, a lossy ICC blob — wrote the temp beside the final name, 37
  characters longer: from a final path of 223 characters ImageMagick could not
  open it, and every such file was an error (the suite failed 14 tests with a
  long `--basetemp`). ImageMagick writes into the run's short temp folder now
  and Python moves the file; its bytes are the same (measured).
- **Another program's bare JXL copied as it is (#755).** The recompressor's
  verbatim copies (policy copy, lossy ICC blob, keep-smaller) were checked
  with the container walk, which refuses a bare codestream by design (the
  toolkit writes none): an error on every run. A verbatim copy is proven by
  its bytes — size and MD5 against its source — and the delete gate takes
  that proof for such a copy.
- **The wizard's token for runs the child refused (#756).** [D] with an output
  profile on JPEG → JXL, [D] on a 16-bit PNG export with `--bit-depth 8` or
  `--format jpeg` in the expert flags, and a lone `--delete-skipped` in the
  expert flags each asked the HHMM token, then the child exited 2. The wizard
  follows the child's rule and its own parse of the flags, and a lone
  `--delete-skipped` is inert in the children too, as their help says (it was
  refused next to a resize, a colour conversion and the restamps) — while a
  script with `DELETE_SOURCE = True` at its top still refuses
  `--restamp-then-sync` (the review of the fixes, M2).
- **A stale self-hash line (#757).** A JPEG archive rewritten while
  `checksums.md5` was held by another program (or a kill between the swap and
  the line) kept its old self-hash line and read as "swapped" for every
  deleting decode. A self-hash that names other bytes falls back to the
  reconstruction proof, and `--repair-jbrd` re-files the line (the file
  hashed before and after the reconstruction).
- **In-place layouts the wizard did not know (#759).** Mode 5 run AT a folder
  named `JXL_recompressed`, or mode 6 at `<marker>\16B_JXL_small`, put every
  file back on itself; the wizard asked nothing and an unattended preset ended
  with exit 3 at the child's question. Modes 3–7 ask the recompressor's own
  plan now — the confirmation, the child's `--delete-confirm-off` and each
  manifest row alike, under the run's marker and its expert flags.

**Smaller.**
- A custom folder name that hides files is a WARNING naming the setting (#758):
  a decoder set to restore into the exports' own folder (`EXPORT_TIFF_FOLDER =
  "TIFF16"`, the symmetric round trip) hid every export from the encoder's
  mode 6, a recompressor `JXL_FOLDER_NAME = "JXL"` every master in a "JXL"
  folder, said at INFO — only for the files with no source beside the folder
  or in a sibling one (a folder of the tool's own outputs is the common case).
  The skip stays: a decoded TIFF archived again at a
  lossy distance loses a generation, and #710 is why the recompressor skips
  its own names in every mode (scoping the names by mode, as #736 did for the
  transcoder, would not have fixed the sweep's own example).
- The [D] panel of Restore TIFFs and Export PNG 16-bit says what the scripts
  keep: JPEG archives, and (for a PNG) masters that carry their TIFF's tags
  (#760).
- A Ctrl+C during the encoder's planning stops at once; the queued page
  analyses and sync checks are cancelled (#761).
- An ExifTool killed while it rewrote a temp left `<temp>_exiftool_tmp`,
  which no sweep removed and a failed serve job listed as its output (#763).
- Messages (#764): the staging line after a copy that landed complete said
  "the file under that name is the OLD one"; a run sharing its staging folder
  with a live one called that run's waiting outputs failed conversions; the
  decoder's cause of a failed copy was a WARNING, so a serve answer's `error`
  had only "see above"; a failed MIE dump said nothing after its colon.

**Left as it is.** A Ctrl+C typed in the console reaches cjxl and ExifTool
too, so the files in progress end as errors (no source is deleted); and an
export retouched since its decode is still overwritten by a re-run — a pixel
sum on the transcoder's exports, as the decoder has, is for a later release.

**Verification.** With libjxl 0.13.0: 4598 tests pass (1 skipped); the
real-photo battery passes all 183 checks (1503 s), in folders named with
Japanese characters, `[ ]`, a space and `%`. A side-by-side run against rc7
on real photos (27 scenarios, both lanes) differs only in the version written
into the logs and into each file's history, and so do the wizard's
transcripts (22 sessions, both screens). photo-backup's contract test passes
(33, JP-1 to JP-24). Every fix has a test that fails on rc7. An independent
review of the fixes (Opus) found two holes in them — W2's swap could still be
cut by a second Ctrl+C or a kill (M1), and S3 let a script set to delete run
`--restamp-then-sync --delete-skipped` (M2) — and five smaller ones; all are
fixed, each with a test that fails on the code before them.

The GitHub pages of the earlier test releases were removed to keep the
Releases page short; their notes, tags and commits are in
[prerelease_archive.md](prerelease_archive.md).

## v2.31.0-rc7

**Released 2026-11-22, the seventh test release (pre-release) of v2.31.0**,
superseded by [v2.31.0-rc8](#v2310-rc8) the next day; the last stable
release is [v2.30.2](#v2302). Everything in
[v2.31.0-rc6](#v2310-rc6) is in it. The fixes of a targeted review of the
parts the two sweeps had not read in full — the transcoder's auto mode and
`--repair-jbrd`, the wizard's maintenance menus, and the derivatives,
`--provenance adopt` and restamp of the other three scripts — by two Opus
reviewers, every finding reproduced on real photos in hostile folders, and
one more found by the review of the fixes: 17 bugs, #729–#745, each fixed
with a test that fails on rc6. What to check is
in [upgrading](../upgrading.md); the files written wrong before, how to find
them and what to do, in [known issues](../known_issues.md) — by hand, without
new code (the owner's call: the masters can be made again).

**Scans.**
- **An RGB+IR scan without an `ExtraSamples` tag (#729).** VueScan's RGBI
  scans (4 samples, RGB, no tag at all) got no `jxlphoto-extrasamples`
  marker, and everything after took the infrared for transparency: the
  master's Explorer thumbnail nearly white (mean 158 instead of 27 of 255), a
  sRGB copy see-through (40 % opaque on average: a B&W silver film blocks the
  IR, so the "alpha" is the picture), a restored TIFF declaring the IR as
  alpha — and an encode of that TIFF recording it as real alpha. Such a page
  is recorded as `0` now, unspecified, as TIFF 6.0 reads a missing tag. The
  master's samples were intact (restored bit for bit). For the masters
  already written: a fix by hand with ExifTool in known issues, tried on a
  real rc6 master (thumbnail mean 158 → 26.6, the copy RGB).
- **A grey profile was never really tested (#731).** The cautious ICC test
  always used a colour image; cjxl refuses a grey profile on one ("Gray color
  space not permitted on RGB PNG"), and the verdict was "skip": the lossy
  master of a grey TIFF with a grey profile (EPSON Gray - Gamma 1.8, Dot Gain)
  kept the profile in XMP only, and a viewer that reads the codestream showed
  it with the sRGB curve (gamma 1.8: mid-grey 0.214 linear instead of 0.287).
  A grey profile is tested on a grey image now, as the recompressor's own
  probe does, and the cache's test generation is `t=3`: every cached verdict
  is tested again once. Its 16-bit half reads the decode at 16 bits (it went
  through an 8-bit conversion that clipped it, so it could never fail on
  brightness: the review's S5), and an RGB page carrying a grey profile —
  which cjxl refuses in a colour PNG, and which the probe may now call safe —
  keeps it in XMP only, as a grey page with an RGB profile does (S4). The
  toolkit's decodes, copies and thumbnails used the real profile; lossless
  masters (the default for scans) were not concerned.
- **No copy of a scan's infrared page (#730).** SilverFast writes the IR as a
  page of its own (`jxlphoto-subfiletype:4`): the recompressor's derivatives
  and the transcoder's resized or colour-converted JPEG/PNG made a grey copy
  of it in every delivery folder. They skip it now, like a thumbnail page
  (`_is_mask_page`, common; a page other than the first of a split, the
  review's N4); a plain recompression keeps every page.

**Deleting.**
- **`--provenance adopt` stamped another photo (#732).** The adopt scan used
  the delete gate's 20 dB floor, which only catches a broken encode: a burst
  frame of the same name (25.8 dB from the archive) was stamped as the
  archive's source, and the run deleted that TIFF — or, when it was newer,
  overwrote the other photo's only archive. Now a lossless archive must
  decode pixel-identical and a lossy one reach `ADOPT_MIN_PSNR` — 35 dB, a new
  setting of the encoder, never taken from the settings file: this toolkit's
  masters measure 41–65 dB, unrelated photos 10–12 dB, and the owner asked
  for headroom below the 41 dB found — and a capture time or ImageUniqueID
  both files carry that differs refuses it whatever the pixels say (a tripod
  sequence can be closer than any floor). The archive's own kind (jxlinfo)
  decides the comparison, no longer the run's distance; the capture time is
  compared with `--no-adopt-scan` too (two ExifTool reads, no decode: the
  review's S7). It took a markerless archive (before v2.0.0), a
  folder-merging mode, one name for two photos and the opt-in.
- **The JPEG recovery deletes an archive only on its checksum (#733).** In the
  JXL → JPEG direction the archive was deleted when `djxl --reconstruct_jpeg`
  exited 0. djxl 0.12 and 0.11 rebuild another JPEG, with exit 0, from an
  archive cjxl 0.13 wrote with its defaults (4 of 7 probed; at most 1–2
  levels apart): with such an archive and no `checksums.md5` line (another
  program's, a `.jxl` copied alone), the original JPEG went with its archive.
  An archive goes now only when the recovered JPEG matched its line in the
  same run; without the line, or with `--no-verify`, it is kept, said per
  file. The toolkit writes the line for its own archives.
- **A 16-bit PNG never replaces a master that carries TIFF tags (#734).** An
  IPTC block, Photoshop resources or a scanner's private tags
  (`jxlphoto-tifftag`), which a PNG cannot hold and only the decoder writes
  back, went with the master once a 16-bit PNG export replaced it (14 of 14
  of the TIFF16 fixtures carry an IPTC block). Such a master is kept now,
  said per file. `metadata_written.md` said the opposite of the code there.
- **A decode to TIFF never deletes a JPEG archive (#745).** The TIFF
  decoder's `--delete-source` deleted a lossless JPEG archive after writing a
  TIFF of its pixels: the original JPEG's bytes — and an MPO preview or an
  HDR gain map after its image — went with it. The decoder's side of #692 and
  #733, older than rc7 (rc6 does it too), found by the review of the fixes.
  Its gate keeps a jbrd JXL now, and one whose box cannot be read; only the
  transcoder's bit-exact recovery deletes an archive.
- **JPEG exports are not archived (#736).** A mode-6 JPEG run archived the
  resized or colour-converted exports of masters (`jxlphoto-derived`, e.g. in
  `_EXPORT\JPG_web`) next to the real archives and, with `--delete-source`,
  emptied the export folder. They are left out in mode 6 and in mode 7
  without a subfolder, as derivatives are on the decode side (#602); the mark
  is read from the file's XMP segment in Python, only where it matters — the
  run would write or delete, `--overwrite`, or another source lands on the
  same output (a camera JPEG and an export of one name: every run after the
  first aborted on the duplicate, the review's S2; in auto mode, across its
  JPEG and PNG groups too, the second review's R1) — so a `--sync` over an
  archived library reads nothing (`_image_xmp_mentions`). The recursive search
  also skips the transcoder's own output folders where the run writes them
  (`_decode_output_folder_names`): the renamed `RECOVERED_JPEG_FOLDER` or a
  non-default `--output-name` in modes 1/3, the run's `--export-jpeg-folder`
  in modes 6/7, and mode 4's token wherever it sits (`shoot JPEG_recovered`,
  `JPEG_recovered_shoot`, the review's S3) — with a renamed folder, every
  auto run archived the last run's recovered JPEGs again, one folder deeper.
  Never a settings name for every mode, nor mode 4's token when the decode
  writes the token the encode reads: a symmetric setup (`JPEG_SIBLING_FOLDER`
  = "JPEG") hid the user's own JPEG folders in every run (the second review's
  R2, never released).

**Auto mode and the repair.**
- **The documented `--sync` resume of an auto folder runs (#737).** A JPEG
  and its own archive side by side are each the other's output, so under
  `--sync` one of them was always "newer" and the run stopped ("Output would
  overwrite another input", exit 2) — on every later run. Such a pair is up
  to date now when the archive (with its jbrd box) has a `checksums.md5` line
  that is the JPEG's MD5: neither file is written — nor its copy, with a
  colour conversion or a resize, which would land on the original JPEG
  (refused on every run before the review's S1). Only a pair the run would
  write, or such a copy, is proven, so a plain run hashes no JPEG (S6); the
  archive must be bound to its line by its content too (its self-hash line,
  else a reconstruction), and an archive alone whose copy would land on its
  JPEG (`--from-jxl --to-srgb` in place) is left as it is (the second review).
  Without the line, or with `--overwrite`, the run judges it as before.
- **"Convert to sRGB" reaches the JPEG archives (#735).** Auto mode with
  `--to-srgb`/`--icc-profile` recovered a jbrd archive bit for bit, in its
  own profile (a ProPhoto archive came out ProPhoto), without a word, while
  the lossy masters next to it were converted. A colour conversion sends the
  archives to the convert group, like a resize (the owner's call), and the
  wizard's plan follows. A folder run with `--decode --to-srgb`, which
  recovers the archives bit for bit, says the conversion has no effect (the
  review's N1).
- **The repair audit's answers are checked (#738).** `--repair-jbrd` called
  OK any archive djxl rebuilt something from — with djxl 0.12, an archive of
  #669's kind rebuilt another JPEG and was OK. With its `checksums.md5` line,
  the rebuilt JPEG must be the one the line names (`REBUILDS ANOTHER JPEG`,
  an error, otherwise); a file that cannot be read is `COULD NOT BE READ`, an
  error, never "without jbrd" (`_jbrd_box_state`, common).

**Smaller.**
- A recompressor derivative whose djxl reported neither profile went on as if
  decoded in the file's own space; it is refused now, as the plain
  recompression and the decoder do (#739).
- A failed adopt stamp was a DEBUG line; a warning with its reason now: the
  output stays without provenance marks, and no delete gate gets a proof from
  it (#740).
- When the rename of a failed JXL to `_jxlphoto-error` failed (the previous
  error file open in a viewer), the failed JXL kept its final name and the
  next `--sync` took it as up to date. Another error name is tried
  (`<stem> (2)_jxlphoto-error.jxl`, never over a file), then the failed JXL
  is deleted — this run wrote it, and its source is kept (#741).
- An in-place multi-page group held because a page re-encoded no smaller
  (keep-smaller) was reported as if a page had failed; the line says the page
  stayed as it is — keep-smaller, or a policy that keeps it — and that
  `--no-keep-smaller` replaces a group keep-smaller held (#742).
- The repair's and the relayout's "checksums.md5 updated" were said without
  looking at the write (a db held by another program) (#743).
- Menu 7 asked "Audit only?" before saying the folder was not there, and
  refused a single `.jxl`, which `--repair-jbrd` accepts (#744).

**Speed.** `--restamp-moved` checked each planned output against a sorted
list: quadratic, 18.5 s of silent CPU at 20 000 outputs. A set now.

**Left as it is.** A re-derive in the transcoder does not check which master
the existing derivative came from (re-creatable from the master), and an auto
`--from-jxl --format jpeg --delete-source` still asks the strict HHMM token,
though only JPEG archives can be deleted there (the owner's calls). The
wizard's manifest walk still reports a mode-6/7 JPEG → JXL row whose JPEG
export and camera JPEG share a name as a collision; the transcoder itself now
leaves the export out (the review's N2: the wizard errs on the safe side).

**Tests no longer write the PC's ICC cache.** The suite's and the battery's
lossy encodes wrote their test profiles' verdicts into the real cautious-ICC
cache (`%APPDATA%\jxl-photo\icc-cache`); both run with a throwaway `APPDATA`
now (found by the review).

**Verification.** With libjxl 0.13.0: 4563 tests pass (1 skipped); the
real-photo battery passes all 183 checks, in folders named with Japanese
characters, `[ ]`, a space and `%`. A side-by-side run against rc6 on real
photos (27 scenarios) differs only in the version written into the logs and
into each file's history, and so do the wizard's transcripts (22 sessions,
both screens). photo-backup's contract test passes (33, JP-1 to JP-24).
Every fix has a test that fails without it — on rc6, or for the reviews'
holes on the code before them. Two independent reviews (Opus) checked the
fixes: the first found #745 and seven holes in them (S1–S7); the second, of
those fixes, found no must-fix and two should-fix items (R1; R2, a hole of
the first review's fixes, never released). All are fixed.

## v2.31.0-rc6

**Released 2026-11-22, the sixth test release (pre-release) of v2.31.0**,
superseded by [v2.31.0-rc7](#v2310-rc7) the same day; the last stable
release is [v2.30.2](#v2302). Everything in
[v2.31.0-rc5](#v2310-rc5) is in it. The fixes of a second independent sweep,
of rc5 (Fable's, every reproduction run again before it was cited, the wizard
read by two more agents): 17 bugs, #712–#728 — one of them rc5's own, most of
the others in the wizard — and the plain recompression made faster. What to
check is in [upgrading](../upgrading.md); the masters rc5 wrote wrong are in
[known issues](../known_issues.md).

**rc5's own bug.**
- **A later page of a multi-page TIFF turned upside down (#713).** rc5's fix
  for the EXIF of a later page (#696, review N1: `-IFD0:all<IFDn:all#`)
  copied the page's values through their printed form: Orientation 1 (or 8)
  matched "Rotate 180" (3), any other value gave page 0's, and the page's
  ResolutionUnit was page 0's. The values go across as numbers on both sides
  now (`-IFD0:all#<IFDn:all#`), in a `%` folder too — where page 2 and after
  had taken other pages' values since #696 (page 0's Orientation and
  resolution, page 1's Make, Artist, PageNumber…): the MIE container of such a
  path holds a TIFF's IFD0 and IFD1 only, so the page's values are put in its
  IFD0 and copied from there (the reviews' S5 and second S2). The masters of pages 1 and after that rc5 wrote can carry
  wrong values — mostly camera TIFFs with a thumbnail page; the whole TIFF the
  decoder rebuilds was right (it takes its tags from page 0), so a backup
  restored by photo-backup was not concerned. The known-issues command lists
  every such master. The real-photo battery checks each page's Orientation
  and ResolutionUnit now (it did not, which is how rc5 shipped it).

**Manifests.**
- **The "no" to deleting already-converted originals reaches every row
  (#712).** Each row's options were a copy of the run's made before the
  question, so every child got `--delete-skipped` after "Already-converted
  originals will be KEPT", and deleted them (each with its provenance mark).
  The rows' options are made again after the answer. Already in rc4.
- **Two file rows of one folder with one stem are a collision (#715):**
  `a.tif` and `a.tiff` both write `a.jxl`, and the walk was skipped because a
  file Source counted as its own tree. Its tree is its folder now.
- **A mode-2 Destination inside its Source (#723).** The recompressor puts the
  JXLs already in that folder back on themselves; its own HHMM came up in the
  middle of the manifest, and unattended the row was "Cancelled" while the run
  exited 0. The wizard asks the recompressor's own plan for such a row (its
  in-place confirmation up front, refused unattended), and a cancelled row of
  an unattended manifest is no success. The same test decides a direct run's,
  a repeat's and a preset's confirmation (`_jxl_run_replaces_in_place`): the
  first version of this fix sent such a direct run `--delete-confirm-off`
  without asking anything (the review's M1, never released). Each manifest
  row keeps the in-place answer its confirmation covered (`_in_place_planned`:
  a row whose Destination an EARLIER row had just filled got the flag with no
  confirmation, the second review's S1), and a derivative or a rename in such
  a layout is refused before the token (N1); the folders are compared through
  junctions and 8.3 short names (N5).
- **A missing Source is that row's error (#724).** It stopped every other row
  with a message calling it a wizard bug; now the other rows run and the run
  ends with an error (the owner's call). A CSV saved with `;` between its
  columns is refused when it loads, naming the separator; a cell over 128 KB
  is a message, not a traceback (#726).

**The wizard.**
- **Menu S reaches the jobs of the same session (#716):** each script applied
  the overlay when the wizard imported it, and the wizard sent the old value
  on the command line. Menu S applies the file again to the loaded scripts
  (`_refresh_child_overlays`, from the values they had before the overlay;
  the other tools' folder names are read again, the review's S3). The suite
  puts those values back after every test (the review's S2: a menu-S test
  had left its setting for the next test of its worker).
- **Menu 9 (#718, #719, #728):** the TIFF → JXL distance changes the last job
  only when that job archived TIFFs (a JXL → JXL repeat ran at it); a new
  staging folder, or "none", reaches the next job; "Confirm before delete?",
  saved and read by nothing, is gone.
- **Presets and repeats (#717, #720, #721):** an auto JPEG export no longer
  becomes the memory of "Get the original JPEGs back" (two tasks share that
  conversion; it happened with rc5's own configs too, until a recovery had
  run); a mode-6/7 job saves the export marker it ran with (the owner's call);
  a mode-2 repeat compares its folder as a path and shows its output folder.
- **A `--delete-source` typed in the expert flags counts like [D] (#725,** the
  owner's call**):** the option rules see it, the overwrite guard a task
  remembered as "off" stays on (said), `--no-overwrite-guard` or a derivative
  flag next to it is refused before the HHMM, and so is a manifest whose rows
  cannot all delete (use [D] there: the wizard leaves the delete out of those
  rows). Each of these was refused by the script after the token. The option
  rules read every registry option typed in the flags, by the child's own
  parse (`_flags_set_options`: `--restamp-then-sync`, `--exiftool-ignore-minor`
  typed there, the review's S1), the decoder's `--none` counts like its decode
  mode, the JPEG → JXL convert's `--icc-profile`/`--resize-*` too, and a
  profile on the bit-exact route, which ignores it, is not refused (N3); a
  maintenance mode typed there (`--restamp-moved`,
  `--refresh-explorer-thumbnails`) is refused next to a delete, and a lone
  `--delete-skipped` conflicts with nothing (the second review's N3, N2). The review
  names where such a delete comes from, and a [D] manifest whose every row
  loses its delete asks no "will be DELETED" token.
- **A distance typed as `nan` (#727)** was 0, lossless, without a word.

**Copies and thumbnails.**
- **The transcoder's copies of an RGB+IR scan (#714):** a resized, sharpened
  or colour-converted JPEG/PNG weighted its colour by the infrared (taken as
  alpha) and a PNG copy carried it as transparency. Every transcoder
  derivative leaves it out now, with its `jxlphoto-extrasamples` marker; a
  faithful decode keeps the JXL's channels (the owner's call). #695 had fixed
  the recompressor.
- **The Explorer thumbnail made from the file (#722)** of a lossy master whose
  profile is in XMP only (the encoder's "skip") was in the wrong colours. A
  decode in the file's own space takes the carried profile when it fits the
  pixels, as the transcoder's direct decode does (#568); djxl now always
  writes `--orig_icc_out` for the thumbnail (a few hundred bytes).

**Speed.**
- **The plain recompression shares the cores too (P1).** rc5 gave each
  derivative's cjxl its share of the cores (`--num_threads`, V1) but not the
  plain JXL → JXL recompression's. Measured by the sweep on C: with the PC
  quiet, 40 masters d=0.1 → d=1 e7, 8 workers, three runs each: 23.3 → 19.7 s
  (−15 %), the 40 codestreams identical.

**Left as it is.** A preset saved before rc5 can still replay the [D] answers
#706 stopped saving (`--provenance adopt`); the owner's presets are clean, and
a new save of the preset clears them.

**Verification.** With libjxl 0.13.0: 4526 tests pass (1 skipped); the
real-photo battery passes all 183 checks, one of them new (each page's
master keeps its page's Orientation and ResolutionUnit — rc5 fails it on the
real Fuji and NX Studio TIFFs), in folders named with Japanese characters,
`[ ]`, a space and `%`. A side-by-side run against rc5 on real photos
differs only in the version written into the logs and into each file's
history. photo-backup's contract test passes (33, JP-1 to JP-24). Every fix
has a test that fails without it. Two independent reviews (Opus) checked the
fixes: the first found one must-fix (the first version of #723's fix let a
direct mode-2 run replace files in place without asking) and five should-fix
items; the second, of those fixes, found no must-fix and two should-fix
items (#723 in a manifest chain, the rest of #713's `%` case). All are fixed.

## v2.31.0-rc5

**Released 2026-11-22, the fifth test release (pre-release) of v2.31.0**,
superseded by [v2.31.0-rc6](#v2310-rc6) the same day; the last stable
release is [v2.30.2](#v2302). Everything in
[v2.31.0-rc4](#v2310-rc4) is in it. The fixes of an independent full sweep of
rc4 (Fable's, its reproduction scripts run on real photos in hostile
folders): 22 bugs, #690–#711, most of them unusual combinations, three that
could cost an archive in the setups they describe; and three speed-ups that
leave the files as they were, but for the Explorer thumbnail's bytes. What to
check is in [upgrading](../upgrading.md): a colour-converted JPEG/PNG export
never deletes now, a failed check before a delete renames the JXL, Ctrl+C
finishes the files in progress, and the wizard remembers each task's own
values.

**Sources that could be lost.**
- **The recompressor no longer re-encodes a file whose encode record it
  could not read (#690).** When the planning batch that reads the records
  stalled or timed out, every file in it read as "no record — unknown
  origin", which is converted by default: a lossless film scan was
  re-encoded lossy in place with exit 0, past the film-scan, regeneration and
  downgrade guards. "Cannot tell" is not "no record" (the rule of #563): such a
  file is left as it is and counted as an error.
- **A colour-converted JPEG/PNG of a JXL is a derivative (#691,** the owner's
  decision**).** The transcoder's `--to-srgb` and `--icc-profile` made a 16-bit
  PNG that carried the master's provenance marks; a later run with
  `--delete-source --delete-skipped` took it for the master's copy and deleted
  the ProPhoto master. Now such an output is marked `jxlphoto-derived`, carries
  no src/srcsum and never deletes its source, as the recompressor's
  `--output-icc` always did. For the files older versions made: the delete
  gate keeps a master whose 16-bit PNG has another colour profile than the one
  the master carries (a faithful decode embeds exactly that profile, measured
  on lossless and lossy masters; [known issues](../known_issues.md) says how to
  find them where the master carries none), and the same colour-only command
  run again skips such an export of the same master, as before, instead of
  refusing it (`--overwrite` remakes it as a derivative).
- **A JPEG archive is never deleted by a decode of its pixels (#692).** A
  lossless JPEG → JXL archive (`jbrd`) decoded to a 16-bit PNG with
  `--delete-source` was deleted, and the original JPEG with it — an Ultra HDR
  gain map included. Only the bit-exact recovery deletes it now.

**Files written wrong.**
- **An ICC probe that could not run is not a verdict (#693).** With
  `ICC_PNG_STRATEGY = cautious`, a probe that failed for a passing reason (cjxl
  or djxl timing out under load) was cached as "unsafe", and every later lossy
  master with that profile went out without the ICC in its codestream. It is
  "cannot tell" now: nothing cached, and that file keeps its profile in XMP
  only (the way that always encodes), with a warning; a profile cjxl itself
  refuses (its own error, twice) stays the cached verdict "skip", as before.
  The probes' timeouts read `CJXL_TIMEOUT` (they were 120 s).
- **cjxl's version asked twice (#694).** When `cjxl --version` did not answer
  in 10 s, the libjxl 0.13 flags were left out without a word (#669: JPEG
  archives that djxl 0.12 rebuilds differently; #670: an all-opaque alpha
  dropped). The probe tries again with 60 s, and a run that encodes and still
  cannot tell says so (the owner's choice: a warning, not a refusal).
- **RGB+IR film scans (#695, #700).** The recompressor's resized copy of a
  4-sample scan weighted the colour by the infrared (taken as alpha) and came
  out RGBA; its Explorer thumbnail was flattened on white through it. A
  channel the encoder marked as not alpha (`jxlphoto-extrasamples:0`) is left
  out of both now.
- **Each page of a multi-page TIFF keeps its own EXIF (#696).** For the tags
  several pages carry, page 0's master took the last page's value
  (`PageNumber 1 2`, an `Artist` of page 1, a SilverFast scan's
  `CompressedBitsPerPixel`); it was so before #684 too. Every page's master
  takes its own page's now (in a folder with `%`, the first two pages).
- **A caption with `|` is kept as written (#697):** `Tokyo|Kyoto` became
  `Tokyo | Kyoto` when the encode record's clean-up re-joined every field.
- **Private TIFF tags from 65000 up come back (#698):** ExifTool knows those
  codes by name (65000 is Adobe Camera Raw's OwnerName) and the decoder's EXIF
  copy, after the tokens were written back, moved them. The camera's own EXIF
  tags of the same names (WhiteBalance, Contrast, OwnerName, SerialNumber)
  are kept beside them.
- **A TIFF re-exported during its encode (#699)** left the old version as its
  master, newer than the new TIFF, so every sync after it said "up to date".
  The encoder compares the TIFF with what its page read before the JXL takes
  its name now, delete or not; a TIFF gone meanwhile keeps its JXL.

**Runs that said OK, stopped late or never redid.**
- **A failed check before a delete is an error (#701,** the owner's
  decision**).** With `--delete-source`, a JXL that failed its round-trip check
  kept its TIFF but also its final name, the run said OK and the next sync
  took it for up to date. Now the run exits 1 and each failing page's JXL
  stays beside its TIFF as `<name>_jxlphoto-error.jxl`; no script takes such a
  file as a source, and the next run encodes the TIFF again. A check that
  could not run (djxl killed, a locked file) keeps the TIFF and renames
  nothing.
- **Ctrl+C (#702).** In the encoder, the decoder and the transcoder the pool
  waited for every queued file (12 of 12 converted after a Ctrl+C at the 2nd)
  and the run ended without its summary. Now no file starts, those in progress
  finish, no source is deleted after it, the summary is printed and the exit
  code is 130; a second Ctrl+C stops at once. During a run's planning a
  Ctrl+C still stops at once, as before.
- **The decoder redoes a TIFF restored from an incomplete page group (#703).**
- **The wizard (#704–#709).** A new job started from the last values of ANY
  task: after an 8-bit PNG export, "Restore TIFFs" asked for 8-bit TIFFs;
  after copies made in `sRGB_JXL`, the next masters went there. Each task
  remembers its own last run now (the staging folder and the number of
  workers stay the last job's), and a default changed in Settings reaches
  every task. The last job saved is the run itself: a
  "Repeat last job" no longer replays `--provenance adopt` or
  `--no-overwrite-guard` an earlier job had answered (the second is refused
  next to a delete, after the HHMM). A script setting changed in menu S
  reaches the next job. Two manifest holes: an `--export-marker` in the expert
  flags now counts for the collision check, and a JXL → JXL row into its own
  folder in mode 2 is seen as in place.
- **The recompressor's own folders by their settings' names (#710),** and the
  jxlinfo notes said once per job of a `--serve` process (#711).

**Faster, the same files.**
- **cjxl's threads shared among the encodes running at once (V1).** Each cjxl
  starts one thread per logical core, so 8 to 16 at once were hundreds of
  threads on 32 cores. With several workers each gets max(4, 2 × cores ÷
  encodes at once); one encode alone keeps them all. The files are byte for
  byte the same with any thread count (lossy and lossless, `--buffering 0`,
  16-bit RGB and 8-bit gray, measured). Fable measured it alone: 7.5–13 % faster with 8 to 16 workers (40 varied exports, Explorer thumbnails on and off).
- **The Explorer thumbnail from the image in memory (V2,** the owner's yes**).**
  The encoder decoded each new master again to make its 768 px thumbnail; it
  makes it from the TIFF page it already holds now, in the page's own profile,
  before cjxl; the recompressor's sRGB copies from the pixels it has just
  converted. Compared with the decode on 73 real outputs: identical wherever
  the TIFF has a colour profile, within 0.25 levels on average without one
  (the old route ran an sRGB → sRGB conversion there). The thumbnail box's
  bytes differ from rc4's. Together with V1, measured with the PC quiet (37 varied exports, 40 outputs, 8 workers, thumbnails on, sources and temp folder on an NVMe drive): archiving 22.3 → 17.6 s (−21 %), their sRGB copies 32.5 → 26.0 s (−20 %).
- **The decoder's 8-bit preview by a table (V3):** the same byte for every
  16-bit value as the rounding it replaces, 0.68 → 0.38 s per 45 MP page; decoding the same 40 masters 13.5 → 11.8 s (−13 %).
- Tests: 4464 pass; the real-photo battery 182/182; photo-backup's contract
  33/33 (JP-1 to JP-24). Every fix has a test that fails on rc4 (or, for a
  hole a review found in a fix of this round, on the code before that
  review). Two independent reviews of the fixes found 2 + 1 must-fix and
  8 + 3 should-fix problems, all fixed (among them: Ctrl+C in a delete gate,
  a profile cjxl refuses, the camera's EXIF tags of the same name as a
  restored private tag, an export of the master overwritten). side_by_side
  against rc4 on real photos differs only in the version written into the
  logs and the XMP history; the wizard's transcripts only in that version,
  the task memory in the config and one "from" label.

---

## v2.31.0-rc4

**Released 2026-11-22, the fourth test release (pre-release) of v2.31.0**,
superseded by [v2.31.0-rc5](#v2310-rc5) the same day;
the last stable release is [v2.30.2](#v2302). Everything in
[v2.31.0-rc3](#v2310-rc3) is in it. Three small changes, two of them found by
photo-backup while it moved to `--serve`; none changes a file the toolkit
writes. One thing to check, only for a program that starts the scripts with
a TMP of its own: a TMP of 261 characters or more is refused
([upgrading](../upgrading.md)).

- **A tool's error message on one line, with its whole cause (#688).** When
  cjxl, djxl, ImageMagick or ExifTool failed, the file's ERROR line quoted the
  last 200 characters of what the tool printed, line breaks included. cjxl and
  djxl print their version banner and their progress first and the cause
  after them, so the line began inside a sentence (`cjxl:  be created.
  Possibly there is too much tail data.`) or was the banner itself, the cause
  on the next lines of the log, which carry no time and do not start with
  ERROR (photo-backup found it on 19 real JPEGs; a JPEG of the test photos does
  the same). Now the lines that say something — not libjxl's banner, progress
  or speed — go on the ERROR line whole, joined by ` | `, the last ones that
  fit in 400 characters; a line too long keeps its start and its end.
  ExifTool's messages, quoted by their first 200 characters in 16 places, go
  the same way. `--summary-json` and a serve answer's `error` carry the same
  text; the recap at the end of a run keeps a long one's start and its cause.
- **A TMP of 261 characters or more is refused (#689).** On Windows a process
  whose TMP — its TEMP when TMP is not set — is 261 characters or longer
  hangs when it starts another program, before that program runs, with
  nothing on the screen: a run waited forever on its first `djxl --version`.
  It is Windows, not the toolkit: the process stops inside the Windows call
  that hands out the temp folder, which starting a program makes, and Python
  starting `cmd` hangs the same way (measured on build 26300: 260 runs, 261
  hangs; counted in UTF-16 units, as Windows counts them; a long TEMP is
  harmless while TMP is set, even empty). Every script,
  a serve process and the wizard now stop at their start with exit code 2 and
  the reason. `TEMP_DIR` is not concerned: the toolkit never puts it in a
  program's environment. photo-backup, which points TMP at its work folder,
  found it; it keeps its TMP under 240 characters.
- **`jxl_photo.py encode` (decode, recompress, transcode) starts the script
  before the wizard loads.** The dispatch moved from the last line of the
  file to its top: the wizard's imports and definitions (rich, the option
  registry, the screens) no longer run first. 35–40 ms less a call, measured
  with the PC quiet (20 interleaved rounds of `--version`): encode 413 →
  379 ms, transcode 312 → 272 ms. Python still compiles the whole
  11 000-line `jxl_photo.py` first (about 60 ms), as it does for any script
  it runs; started directly, the encoder takes 246 ms and the transcoder
  110 ms.
- An independent review of the three changes found three things to fix, all
  fixed: two decoder messages still quoting ExifTool's text with its line
  breaks, the recap at the end of a run cutting a long reason's end (where
  the cause is), and an empty TMP refused although Windows takes it.
- Tests: 4394 pass; the real-photo battery 182/182; photo-backup's
  contract 31/31 (JP-1 to JP-23, its v0.14.0-rc7 test); side_by_side against rc3 differs only where a tool's
  error is quoted (a JPEG of the test photos: `cjxl: Getting pixel data
  failed.` instead of cjxl's banner with the cause on the next line).

---

## v2.31.0-rc3

**Released 2026-11-22, the third test release (pre-release) of v2.31.0**,
superseded by [v2.31.0-rc4](#v2310-rc4) the same day;
the last stable release is [v2.30.2](#v2302). Everything in
[v2.31.0-rc2](#v2310-rc2) and [v2.31.0-rc1](#v2310-rc1) is in it. A speed
round in two phases (plan 261121), each checked by an independent review,
then a focused review of the four places where a bug costs files (the delete
gate, the kept-open ExifTool, the decoder's single write, serve mode); every
finding fixed. One thing to check when upgrading: a temp folder with `%` in
its path is refused ([upgrading](../upgrading.md)).

- **ExifTool kept open** (`EXIFTOOL_STAY_OPEN = True`, Windows; in the
  settings overlay too). Each script starts ExifTool once
  (`-stay_open True -@ -`) and hands it the per-file commands one at a time:
  about 15 ms a command against 197 ms for a fresh process (a 45 MP two-page
  TIFF had started nine). Each process is in a Windows Job Object of its own:
  it ends with the script however the script ends, and a timeout ends a
  launcher's child too. Idle processes are kept up to eight, the most recently
  used first, so the others close after two idle minutes. A command written to
  it that it ended without answering is a failure and is never sent again (a
  write could run twice); one it refused before running (an option that took
  the marker line) is answered at once from its `{ready<N>}` line, instead of
  after the whole timeout. Two kinds of command still get a process of their
  own, because ExifTool changes how LATER commands of the same process write
  or read XMP after them: a copy of XMP fields from a file (Google's container
  item then came out `GItem:` instead of the file's `Item:`) and a struct
  write other than `xmpMM:History` (a flattened tag of that struct was then
  read back empty). The History append, then the reads the scripts make,
  answer exactly as in a fresh process (pinned by a test). `False` goes back
  to one process per command.
- **The decoder writes a TIFF's metadata in one pass.** ExifTool rewrites the
  whole TIFF for every command that writes (241 MB and 0.7 s for a 45 MP
  page), and a decode made four. Now the JXL's XMP block goes into a small
  file of its own, the XMP edits (dc:Relation, the provenance markers, the
  pixel sum, the History entry, the orientation's XMP line) are made there,
  and one command writes the EXIF, that block and the IPTC into the TIFF.
  Maker notes ExifTool cannot parse are still an error with the
  `--exiftool-ignore-minor` hint (a 1x1 probe asks what the old second write
  would have said). The marker is read back at the end of the same batch: a
  copy whose XMP did not arrive fails, never reports OK. On 19 real TIFFs
  (film scans, SilverFast, NX Studio, phones) decoded by rc2 and by this
  release: the same pixels and the same tags, only the preview's offset in
  the file moves; 34.3 → 23.3 s with 4 workers.
- **EXIF values copied exactly (#684).** Every EXIF copy goes by value
  (`-exif:all#`), the container of a `%` path too: `MaxApertureValue` f/2.83
  no longer comes back f/2.8, a phone's `FocalLength` 6.62 mm no longer
  6.6 mm. New masters, decoded TIFFs and copies therefore differ in those
  bytes from what an older version made of the same file; existing files are
  not redone.
- **The generated sRGB profile has a fixed date everywhere (#685):** the
  transcoder's `--to-srgb` and the decoder's `--target-icc srgb` gave outputs
  a few bytes apart on different days. The transcoder's cached profile is
  named after its content, so an older cached file it cannot replace (held
  open, read-only, another account's) never sends `--to-srgb` back to
  `-colorspace sRGB`.
- **"Error opening file" is a failure (#686).** ExifTool answers a
  `-TAG<=FILE` that exists but cannot be opened (held by another program)
  with that line and exit status 0 when the command wrote anything else; the
  encoder's XMP and EXIF preloads could then be missing from a master that
  reported OK. Every script now treats it as a failed command.
- **A temp folder with `%` is refused (#687)** at the start of every run and
  serve process: `TEMP_DIR`, or the system's TEMP/TMP when it is unset.
  ExifTool reads a `%` in a file name as a format code; in such a folder some
  steps failed file by file and the encoder kept only the XMP fields ExifTool
  can write.
- **One decode per page for the Explorer thumbnail and the page check** of
  `--verify-roundtrip` without `--delete-source` (photo-backup's command):
  the check takes the thumbnail's decode when the file's codestream is the
  same (sha256).
- **The checks before a delete start in parallel**, in the run's
  memory-capped worker count, only for the TIFFs the cheaper checks do not
  already keep; each TIFF still has the same checks in the same order before
  its own delete, and a check that fails with an exception keeps its TIFF and
  lets the gate go on. A deleting run of 6 TIFFs: 11.3 → 9.0 s.
- **The content sync hashes up to 4 TIFFs at once.**
- **The recompressor's ImageMagick PNG stays in memory** (no `conv.png` in
  the temp folder for table/LUT profiles, resized or sharpened copies),
  through a 1 MB pipe: through Windows' default pipe ImageMagick waited for
  the reading thread on every piece (a 13 MB PNG took 2.0 s instead of 1.0
  for a file). Six masters resized to 2048 px: 4.1 → 3.6 s.
- **Serve mode (`--serve`; encoder, decoder, transcoder).** For a program
  that converts many files one call at a time (photo-backup does not use it
  yet). Started once, a serve process reads one JSON job per line (`id`,
  absolute `input` and `output`), runs each exactly as a single call with the
  serve line's options, and answers one JSON line per job (`exit`, the new
  `outputs` of the folder, `error` = the first two ERROR lines or what the job
  printed on stderr), after a presentation line with the version and before an
  end line at EOF. It never deletes and never asks: the delete and
  confirmation flags, `--clean-staging`, each script's maintenance modes and
  `DELETE_SOURCE`/`DELETE_SKIPPED` set in the script refuse it before the
  first job. One log for all its jobs; fds 0 and 1 point at NUL, so nothing a
  run prints can reach the answers or fill a pipe nobody reads; the per-file
  caches are emptied before each job; an unexpected exception is answered and
  ends the process; on Windows its cjxl, djxl and ExifTool end with it. 30
  JPEGs archived through one serve process instead of a call each: 8.9 →
  4.8 s; 4 TIFFs with every page checked: 13.5 → 10.8 s; the same outputs.
  The wizard refuses it in the expert flags. Each script's page has a "Serve
  mode" section.
- **The failed files again at the end** of a run with errors: `Errors (N):`
  and the first ten `  -> file: reason` as WARNING lines, for whoever reads
  only the last lines (not with `--summary-json`: the wizard prints its own
  list; photo-backup counts only the lines that start with ERROR).
- **[known_issues.md](../known_issues.md):** the bugs that changed files the
  toolkit wrote, which versions, how to find those files (an ExifTool `-if`
  on the History's version) and what to do.
- Measured on copies of real photos in folders without `%`, rc2 against this
  release: 4 TIFFs archived one call each with every page checked (photo-
  backup's way) 16.9 → 13.2 s; 6 TIFFs with 6 workers 6.7 → 6.3 s; 6 masters
  decoded 5.1 → 4.2 s; a deleting run of 6 TIFFs 11.3 → 9.0 s; 6 masters
  resized to 2048 px 4.1 → 3.6 s.
- Tests: 4369 pass; the real-photo battery 182/182; photo-backup's contract
  22/22; side_by_side against rc2 shows only the intended differences (the
  EXIF-derived Composite values, one DEBUG line, the usage line naming
  `--serve`).

---

## v2.31.0-rc2

**Released 2026-11-20, the second test release (pre-release) of v2.31.0**,
superseded by [v2.31.0-rc3](#v2310-rc3) two days later;
the last stable release is [v2.30.2](#v2302). Everything in
[v2.31.0-rc1](#v2310-rc1) is in it. One change, in the recompressor; nothing
to do when upgrading.

- **An sRGB copy's colour is converted in Python.** An `--output-icc`
  derivative was converted by ImageMagick, which wrote a 16-bit PNG of up to
  270 MB per 45 MP master into `TEMP_DIR` for cjxl to read back: 35 % of an
  sRGB run's CPU, and on a slow temp disk that PNG set the pace of the whole
  run. Now, when the
  master's profile and the target are both plain matrix/shaper profiles (a
  3×3 matrix with gamma or sRGB-form curves — `curv` with 0 or 1 entry,
  `para` types 0 and 3, no LUT tag: Pillow's sRGB, AdobeRGB, ProPhoto and
  the other working spaces), `_derive_pixels` converts the decoded master
  itself with littleCMS's own math for such a pair — what ImageMagick runs
  for `-intent Relative -black-point-compensation`, each curve evaluated as
  cmsgamma.c does — and hands the PNG to cjxl on its standard input
  (`make_png_bytes`, the encoder's, now in the common module). Profiles it
  does not reproduce (table curves, scanner LUT profiles, curves that do not
  start at black), a resize, a sharpening, a grey master and a lossy ICC
  blob keep ImageMagick. `FAST_COLOR_CONVERSION = False` (top of
  `jxl_recompressor.py`, or the settings overlay) uses ImageMagick for
  everything. The end of the run says how many copies took each route
  (`Colour conversion: N in Python, M with ImageMagick`).
- **How it stays fast inside 25 workers** — three choices, each measured:
  the target curve is read from a table of 2^20 entries indexed by the square
  root of the linear value (a `pow` per sample made the run slower than
  ImageMagick: the threads waited on each other); the tables are built once
  per run and shared by every worker (built per file, 24 workers' copies did
  not fit in the CPU's cache and the run gained nothing); the image is
  converted in chunks of 65 536 pixels with its buffers allocated once. The
  PNG a worker holds while it waits for a cjxl slot counts in the memory
  budget (8 bytes per pixel).
- **The same copies.** On 60 real masters the conversion is never more than
  1 apart in 65 535 from ImageMagick's (1.56 % of 6.8 billion samples at 1).
  The encoded copies have the same quality (PSNR against the reference
  conversion equal to 0.01 dB) and the same size (43 939 KB against
  43 940 KB on 5 masters). Near black, a colour outside the target's gamut
  converted to a pure-gamma target (AdobeRGB) can differ by 2 or 3 levels,
  where ImageMagick's own result strays from the exact computation too; an
  sRGB target is not affected. Copies already made are not redone: the
  recipe they record is the same.
- **Measured** (60 masters of a real library, sRGB copies at d=0.7 e7,
  30 workers asked, 23–28 after the memory cap; rc1 and rc2 one after the
  other): 133 → 123 s with the temp folder on an NVMe drive (−8 %),
  176–196 → 121 s on a SATA SSD (−31 to −38 %), 16 % less CPU. ImageMagick's
  CPU fell from 1 370 to 210 s (what is left is the Explorer thumbnails), the
  Python process's rose from 55 to 400 s, and cjxl took 9 % more (it shares
  the memory and the caches with the conversion).
- **Tests:** `tests/test_fast_colour_conversion.py` (36: the profiles
  accepted and refused; the conversion against ImageMagick on every 16-bit
  value and on the whole out-of-gamut RGB cube; chunking; real runs both
  ways at d=0 and d=1; alpha; the fallback to ImageMagick after a failure;
  the tables built once per run; the memory budget). The real-photo battery
  converts real masters both ways and compares them (182 checks).

AGENTS.md now names photo-backup's contract items JP-1 to JP-21.

## v2.31.0-rc1

**Released 2026-11-20, a test release (pre-release) of v2.31.0**,
superseded by [v2.31.0-rc2](#v2310-rc2) the same day; the last
stable release is [v2.30.2](#v2302). One change, in the TIFF encoder. When
upgrading, only command lines that pass `--verify-roundtrip` without
`--delete-source` behave differently ([upgrading.md](../upgrading.md)).

- **`--verify-roundtrip` without `--delete-source` checks every page.** Up to
  v2.30.x the flag was only the delete gate's pixel check: given without a
  deletion, the encoder logged "has no effect without --delete-source …
  Nothing will be verified" and wrote the JXL unchecked. photo-backup's
  encode command (its contract item JP-2: `--mode 0 … --workers 1
  --verify-roundtrip`, never deleting) counted on that check. Now
  `convert_one` decodes each page it writes (djxl, the PAM in memory, #673)
  and compares it with its TIFF page before the page takes its final name
  (`_VERIFY_EACH_PAGE`), with the delete gate's own `_verify_roundtrip_page`:
  identical pixels for a lossless page; for a lossy one the source's
  brightness (mean ratio between 0.7 and 1/0.7) and a PSNR of at least
  20 dB. A page that fails, or cannot be checked (djxl fails, a lossy ICC
  blob, a 12-bit or float page without imagecodecs), is an error: its partial
  output is removed, a JXL already there is not replaced, and the run exits
  1. A deleting run still checks in its gate only, never twice; a run without
  the flag decodes nothing; the wizard sends the flag only together with
  `--delete-source`, so its presets do not change.
- **What it needs:** djxl, checked once before any file (exit 1 without it).
  imagecodecs is not required up front: only a page djxl writes no PAM for
  (12-bit, float) takes the PNG route that needs it, and such a page fails
  closed instead of every TIFF of the run.
- **Measured** (2026-11-19, 69 real TIFFs — camera exports and film scans —
  8 at a time, effort 7): the check adds 18 % to the TIFFs' time, and all
  73 pages pass (28 lossless with identical pixels; 45 lossy, PSNR 49.7 to
  70.3 dB). The real-photo battery now runs photo-backup's command on every
  TIFF fixture (91 TIFFs, 107 pages, all verified), and photo-backup ran a
  backup and a restore of 20 real two-page TIFFs with this code, plus a
  forced failure.

## v2.30.2

**Released 2026-11-15.** Supersedes v2.30.2-rc1 and v2.30.2-rc2; the last
stable release before it is v2.30.1. The code is v2.30.2-rc2's plus one more
saving in the decoder (round 88, #682) and one fix from a review held before
the release (round 89, #683). Nothing to do when upgrading.

- From [v2.30.2-rc1](#v2302-rc1) (round 86, #671): the Explorer thumbnail is
  made from a decode in memory, not a 270 MB temporary image per output.
- From [v2.30.2-rc2](#v2302-rc2) (round 87, #672–#676, #679–#681): resized
  copies, sRGB copies, decoded TIFFs, the round-trip check before a delete
  and the JPEG archive's delete gate decode into memory instead of a
  full-size 16-bit PNG in the temp folder; the encoder writes each master
  once instead of seven times; planning hands exiftool a metadata stub of
  each JXL instead of the whole file. Every output the same byte for byte,
  except a grey resized JPEG copy, now marked as a copy (#672).
- **Measured for this release**, the released code against v2.30.1 on one
  45 MP photo (a 241 MB Z8 TIFF, its 39 MB master at d=0.05), one at a time,
  NVMe, libjxl 0.13.0, Explorer thumbnails on (`JXLPHOTO_JXL_THUMB=1`).
  Bytes from each process's own write counter (every child in its own job
  object, the Fable's `iomon.py` of round 87), bytes fed through a pipe left
  out. Written to disk: archiving 520 → 79 MB (275 → 79 MB without the
  thumbnail), the round-trip check before a delete 206 → 0 MB, a resized
  JPEG 209 → 2.5 MB, a resized JXL 241 → 19 MB, an sRGB JXL 734 → 282 MB
  (489 → 282 MB without the thumbnail), decoding to TIFF 2,376 → 1,205 MB
  (1,687 MB with rc2's code, before #682). Time: resized JPEG 14.1 → 4.5 s,
  resized JXL 13.9 → 4.4 s, sRGB JXL 20.2 → 10.7 s, decoding 15.8 → 5.6 s,
  archiving with `--delete-source` 17.5 → 8.0 s. v2.30.0 behaves as v2.30.1
  on all of these.
- **New in the final — decoding skips two ExifTool commands that found
  nothing to change (#682).** The decoder wrote the whole TIFF once per
  ExifTool command, six times; two of them deleted tifffile's default
  `Software` and `ImageDescription` from the JPEG preview page, which #681
  already writes without them (like every page: `metadata=None,
  software=''`). ExifTool writes a whole temporary copy of a TIFF even for a
  command that changes nothing (measured: "0 image files updated", 241 MB
  written, 0.7 s for a 45 MP page), so those two cost 482 MB and 1.4 s per
  TIFF for nothing. They are gone; the four that remain each change the file
  (the EXIF copy, the XMP block with IPTC, the Relation clear, the markers
  with the History). Proven on the owner's real photos (25 real masters and
  25 lossless round trips: the old and new decoders' TIFFs byte for byte the
  same, the lossless ones pixel for pixel the originals, with the same ICC
  profile, byte order, IPTC and XMP) and on the fixtures (93 TIFFs, the
  default strategy and `--basic`).
- **Also new in the final — a JXL with floating-point samples decodes through
  the PNG again (#683).** The release went back to draft for a review of
  rounds 86–88, which found that two of the decodes rc2 moved into memory did
  not fall back to the PNG when djxl writes no PAM at all — as it does for
  32-bit float samples (`JxlDecoderSetImageOutBitDepth failed`): the
  recompressor's `--verify-roundtrip` failed on every float source (its check
  before a delete kept the source), and a plain recompression of a float file
  whose colour is an ICC profile failed. Both decode to the PNG again in that
  case, as in v2.30.1; every other file decodes exactly as before (side by
  side with rc2 and A/B on real files: the same bytes).
- Checked for this release: rc2 rebuilt a real library of 8,438 masters
  from their TIFFs, its JPEG-only archives and part of its sRGB copies with
  no error, about 25% more files a minute than the previous full rebuild
  (2026-11-09, an earlier release) with 15–16 workers instead of 18–19.

## v2.30.2-rc2

**Released 2026-11-14, the second test release (pre-release) of v2.30.2**,
superseded by [v2.30.2](#v2302) the next day; the last stable release is
[v2.30.1](#v2301), and everything in
[v2.30.2-rc1](#v2302-rc1) is in it. The fixes of an audit of what each step
writes and reads on disk (round 87, #672–#676, #679–#681; the Fable's
measurements, the code here). Nothing to do when upgrading. Every file the
scripts write is the same as with rc1, byte for byte, except a grey resized
JPEG copy (#672, a fix).

- **Fixed — a grey derivative JPEG is marked as one (#672).** The
  transcoder's ImageMagick route gave a grey image no profile step, so
  ImageMagick kept the master's EXIF and XMP from djxl's PNG; a master's XMP
  is often larger than a JPEG's 64 KB APP1 segment (SilverFast's mask list:
  109 KB on the IR page of a real scan), ImageMagick wrote it broken, the
  later exiftool writes were ignored, and the copy kept `jxlphoto-src`/
  `srcsum` without `jxlphoto-derived` — the next run refused it as "not a
  derivative of this run". A grey image now gets `+profile "!icc,*"`: its ICC
  stays, the codec's EXIF/XMP go, the metadata is copied from the master as
  for RGB.
- **A derivative decodes its master into memory (#680).** Every resized JPEG
  (JPG MOBILE) and every recompressor derivative (sRGB, resized) had djxl
  write a 16-bit PNG into the temp folder: 232 MB and 8.6 s of libpng
  deflate inside djxl for a 45 MP master. djxl now writes a PAM to stdout,
  read into memory, and ImageMagick reads the samples raw from stdin, for an
  RGB/RGBA master that carries its ICC in XMP, decoded in its own space,
  whose PAM has the depth the PNG would have had. djxl writes a PAM/PPM at
  the FILE's depth whatever `--bits_per_sample` says (0.12 and 0.13; only its
  PNG writer obeys), so a full-size 8-bit conversion of a 16-bit master keeps
  the PNG: fed the 16-bit samples, its pixels came out up to 46 levels apart.
  A JPEG gets the master's EXIF resolution in its JFIF header (`-units`/
  `-density`), which the PNG's EXIF used to give ImageMagick. Grey, a PNG
  output, an ICC blob, an 8-bit source and a master without its ICC in XMP or
  without a resolution keep the PNG route; any failure falls back to it. The
  master's CreatorTool, Relation, resolution and XMP pixel dimensions come
  from one exiftool process, kept for the run while the file keeps its path,
  size and date (`_source_tags`): a derivative asked them up to four times.
- **The encoder writes each master once (#675).** Each exiftool write command
  rewrote the whole master (48 MB copied to append 8 KB), then
  `reorder_jxl_boxes` and the Explorer thumbnail box rewrote it again: 7
  writes, 337 MB for a 48 MB master. The same commands now run on a stub
  (cjxl's boxes, the codestream cut to its first 4 KB) and the master is put
  together in one pass (`_assemble_from_stub`, the box order of
  `reorder_jxl_boxes` shared through `_ordered_box_parts`). Anything the stub
  route cannot do falls back to the old steps on the untouched file.
- **Planning reads a few KB of each JXL (#676).** exiftool reads the whole
  JXL to answer any question (50 MB for a 48 MB master, `-fast` or not), so a
  run with nothing to do — SYNC PHOTOS, a JPG MOBILE whose copies are up to
  date — read every master in full first (86 GB for one year of masters).
  The batch engine now hands exiftool a metadata stub per JXL (every box but
  the Explorer thumbnail, the codestream cut to its first bytes) and maps the
  answers back; anything less than a clean answer for every stub reads the
  chunk from the files as before.
- **The decoder (#681)** takes the pixels from a PAM in memory instead of a
  16-bit PNG (roundtrip and none modes), writes the JPEG preview as page 1 of
  its first writer instead of rebuilding the finished TIFF (2 × 251 MB read
  and written for a 45 MP page), and writes that page without tifffile's
  default tags, so the two exiftool clean-ups that each rewrote the whole TIFF
  find nothing to do (ExifTool still wrote a temporary copy of the TIFF for
  each; v2.30.2 leaves them out, #682).
- **The delete checks.** The round-trip check before a delete (#673) decodes
  into memory: the same arrays, without the 236 MB PNG and its 8.7 s, most of
  a deleting run. The JPEG archive's delete gate (#679) rebuilds the JPEG in
  memory instead of a temp file.
- **A plain recompression of a scanner-profile file (#674)** decodes into
  memory only for djxl's two profile probes; the PNG is made only when the
  "skip" route encodes it.
- **Measured** (99 real masters, 8 workers, NVMe, the clock frozen, every
  output compared byte for byte with rc1's code): JPG MOBILE 137 → 91 s,
  resized JXL 127 → 80 s, sRGB JXL 238 → 165 s, the decoder 72 → 37 s (19
  masters), the round-trip decode of 19 masters 151 → 6.8 s, the ten batch
  readers on 99 masters 36.8 → 12.5 s from the disk cache (a few MB instead of
  3 GB from a hard disk). On a disk as slow as 45 MB/s the encoder writes 97
  instead of 337 MB per 45 MP master. Two more ideas of the audit wait: the
  recompressor's second temp file and cjxl's output in memory need a process
  fed and read at once without a thread, for a gain of under a second per
  file on a healthy disk.

## v2.30.2-rc1

**Released 2026-11-14, a test release (pre-release) of v2.30.2**,
superseded by [v2.30.2-rc2](#v2302-rc2) the same day; the last stable release
is [v2.30.1](#v2301). One fix (round 86, #671). Nothing to do when upgrading.

- **Fixed — the Explorer thumbnail no longer writes the whole decoded image
  to the temp folder (#671).** To make the 768 px thumbnail of an output,
  djxl decoded the full image to a PAM in the run's temp folder (272 MB for a
  45 MP 16-bit page) and ImageMagick read it back, once per output that gets
  a thumbnail (every output when jxl-thumb is installed, the lossless ones
  otherwise). With `TEMP_DIR` and the staging folder on a SATA SSD that had
  slowed down to about 45 MB/s, those writes set the pace of a whole rebuild
  of masters: 7 files a minute, against 34 with the same 13 workers and the
  temp folder on an NVMe drive (2026-11-14). The PAM now goes from djxl's
  stdout into memory (`_run_to_memory`, read in the calling thread like
  `_run_captured`: no reader thread, a timeout that holds), and ImageMagick
  reads the samples raw from stdin (`_pam_raw_input`). Given the PAM itself
  on stdin, ImageMagick copies it to a temp file before decoding it — so it
  does with a PNG or a MIFF, whatever `-limit` says (measured) — and raw
  samples it reads as they come. ImageMagick starts once djxl has exited:
  djxl writes the `--icc_out` profile after the image. A PAM the raw read
  cannot carry exactly (a 12-bit MAXVAL, an unknown tuple type) still goes
  through the file, the old route.
- **The same thumbnails.** Byte for byte the old ones on 114 files: film
  scans (8/16-bit gray, gray with alpha, RGB+IR, RGBA, no ICC profile,
  84 MP), camera exports, phone PNGs, JPEG archives and 12-bit images (the
  file route); djxl 0.11.2, 0.12.0 and 0.13.0 write the same PAM to stdout as
  to a file. Six thumbnails of 45 MP masters with the temp folder on that
  slow SSD: 262.5 s → 7.4 s. On an NVMe drive the time is the same (114
  files alternated old/new: 65.9 s and 68.1 s). The decoded image sits in the
  script for a moment (about 270 MB for a 45 MP 16-bit page, up to twice that
  while it is read), within what each worker already reserves: its cjxl has
  finished by then.

## v2.30.1

**Released 2026-11-14.** Supersedes v2.30.1-rc1 and v2.30.1-rc2; the last
stable release before it is v2.30.0. The code is v2.30.1-rc2's: only the version
number changes. Nothing to do when upgrading; libjxl 0.13.0 is supported and
recommended (0.12.0 and 0.11.2 still work).

- From [v2.30.1-rc1](#v2301-rc1) (round 84, #663–#668): the wizard's file count,
  manifest check and delete preview read every option the run gets (a resize,
  the output folder name, the expert flags), so a manifest whose resized,
  renamed JPEGs land on another row's JPEG is refused before anything runs; a
  manifest row whose Source is a single file runs in mode 2 with an empty
  Destination; the JPEG ↔ JXL count and check are as fast as before v2.30.0;
  edge cases of the delete preview and the decoder's history entry.
- From [v2.30.1-rc2](#v2301-rc2) (round 85, #669–#670): with libjxl 0.13 a
  lossless JPEG archive is still rebuilt bit for bit by every djxl since 0.11,
  and a lossy encode keeps an all-opaque alpha channel. Measured against 0.12.0:
  the same masters, copies, sizes and quality.
- Checked for this release: the suite and the real-photo battery with libjxl
  0.13.0, as for rc2 (results in the release notes).

## v2.30.1-rc2

**Released 2026-11-14, the second test release (pre-release) of v2.30.1**,
superseded by [v2.30.1](#v2301) the same day; the
last stable release is [v2.30.0](#v2300), and everything in
[v2.30.1-rc1](#v2301-rc1) is in it. Tested with libjxl 0.13.0 (released
2026-11-12), and two fixes for it (round 85, #669–#670). Nothing to do when
upgrading.

- **Fixed — with libjxl 0.13, a lossless JPEG archive is rebuilt bit for bit by
  every djxl (#669).** cjxl 0.13 marks the archive of a 4:4:4 or gray JPEG for
  LF smoothing by default (a viewer softens the 8×8 block averages by up to 2
  levels when it shows the JXL); djxl 0.12 and 0.11 apply that smoothing when
  they rebuild the JPEG too, and gave back another JPEG (pixels 1–3 levels off,
  other bytes) for 15 of the 76 JPEG fixtures, and none for one. djxl 0.13 rebuilt
  them all, so nothing was lost. With cjxl 0.13 or newer the transcoder now passes
  `--jpeg_reconstruction_lfs=0` on both paths that write a jbrd archive (the
  lossless transcode, `--force-convert --distance 0` on a JPEG): the same size,
  rebuilt bit for bit by djxl 0.11.2, 0.12.0 and 0.13.0, and shown exactly as
  the archives made with cjxl 0.12. Archives made before were never marked.
- **Fixed — with libjxl 0.13, a lossy encode keeps an all-opaque alpha channel
  (#670).** cjxl 0.13 drops, by default, an alpha channel with nothing in it
  from a lossy encode (`--strip_alpha`); the real-photo battery, run with 0.13,
  caught a 16-bit RGBA scan whose lossy master came back as a 3-channel TIFF.
  With cjxl 0.13 or newer every lossy pixel encode (the encoder, the
  recompressor, the transcoder's convert) passes `--strip_alpha=0`, next to
  the `--keep_invisible=1` it already passed: every channel of the source is
  kept, as with 0.12. Lossless encodes always kept it.
- **libjxl 0.13.0, measured against 0.12.0** (the toolkit's own masters and
  copies, 9 photos and scans, the owner's 346 JPEG archives): masters lossless,
  d=0.05 and streaming decode pixel for pixel the same in both versions, each
  version reading the other's files; byte-identical files at every setting of
  the size table, with the same ssimulacra2; the 0.05 distance floor and the
  memory per pixel unchanged; e9 about a quarter faster; the 346 archives made
  with 0.12 rebuilt bit for bit by 0.13. The suite and the real-photo battery
  pass with it (the battery's first run with 0.13 found #670).

## v2.30.1-rc1

**Released 2026-11-13, a test release (pre-release) of v2.30.1**; the last
stable release is [v2.30.0](#v2300). From this release on a test release is
named `X.Y.Z-rcN` (release candidate), not `X.Y.Z_betaN`: the name is what
each file converted with it records in its history, and `v2.30.1` is kept for
the final release. The fixes of an independent review of v2.30.0 (round 84,
#663–#668). Nothing to do when upgrading.

- **Fixed — the wizard's plan of a run is the run's own command line (#663,
  #664).** The manifest collision check and the delete preview ask each script
  which files a run takes and where each output goes. They used to ask with a
  command line of their own (the input, the output, the mode, the
  conversion, the format, the rename) that left out the resize and the
  sharpening, the wizard's "Output folder name" (`--output-name`) and the
  expert flags. They now ask with the run's own argv (`build_child_cmd`, the
  builder of the run, parsed by the script), and the marker, folders and
  exclusion of that parse are the script's settings during the walk. What it
  fixes: a JXL → JPEG manifest with a resize and a rename re-encodes a JPEG
  archive under the new name, so two rows could write one JPEG while the
  check said nothing (the second row's photo was skipped as existing — a
  derivative never deletes, so nothing was lost but that JPEG); an expert
  `--export-jxl-folder`, `--export-jpeg-folder`, `--export-subfolder`,
  `--exclude-folders` or `--output-name` now moves the plan as it moves the
  run. A new flag that moves outputs needs nothing more than its registry
  entry. The transcoder reads "is this a derivative?" from the flags
  (`_derivative_requested`), not from the settings `main()` fills.
- **Faster — the wizard's file count and manifest check of a JPEG ↔ JXL run
  (#665).** v2.30.0 made them 1.7 to 7 times slower than v2.30.0_beta1. The
  transcoder's finders now take one lstat per file and resolve each FOLDER's
  real path once (resolving every file opened it twice on Windows), a JPEG
  walk cuts the root off a path directly instead of `relative_to` per file,
  the count places files only in modes 6/7 (the only ones that leave a file
  out), and the check asks `_planned_pairs`: routed once per run, each output
  placed once. The file lists are the same. On 80 000 files (SSD, best of two
  runs), JXL → JPEG:

  | | v2.30.0_beta1 | v2.30.0 | v2.30.1-rc1 |
  |---|---|---|---|
  | count, mode 2 / 6 | 1.4 / 4.2 s | 9.0 / 12.6 s | 2.4 / 5.5 s |
  | manifest check, auto, mode 2 / 6 | 4.8 / 8.8 s | 14.6 / 26.0 s | 3.6 / 9.9 s |
  | manifest check, forced, mode 2 / 6 | 4.8 / 8.9 s | 12.1 / 19.4 s | 3.3 / 6.2 s |

  v2.30.0_beta1 counted faster by counting wrong (#655). The encoder, the
  decoder and the recompressor were not slower and are not changed.
- **Fixed — a manifest row whose Source is a file, mode 2, empty Destination
  (#666).** The manifest loader puts the file itself in an empty Destination
  (#657), and the wizard sent it to the script as the output folder in mode 2
  too: every script failed the row ("1 errors", nothing written). The row now
  writes where that script's mode 2 puts a single file — `converted_jxl\`
  next to it for the TIFF encoder and the recompressor, next to it for the
  decoder and the JPEG transcoder.
- **Fixed — the delete preview of a single file in modes 6/7 (#667).** The
  decoder and the transcoder refuse a file in those modes (exit 2); the
  preview counted 1 for it (the decoder always, the transcoder for a file
  inside an export folder). It counts 0, as the encoder's always did.
- **Fixed — the decoder's libjxl version for the history (#668).** Its
  version check asked `djxl --version` itself instead of through the per-run
  cache the History entry reads, so the first entry asked again inside a
  worker; a probe that timed out there would have left the run's History
  without "with libjxl". One probe now, before the workers, like the
  encoder.
- **Changed — test releases are named `-rcN`.** `2.30.1-rc1`, `-rc2`, … then
  `2.30.1`. The wizard's new-release notice reads the new name: a copy running
  `2.30.1-rc2` is told when `2.30.1` is out (GitHub never names a test
  release as the latest one). The older `_betaN` tags are still read.
- Tests: `tests/test_plan_is_the_run.py` pins the wizard's plan to the
  scripts' own dry runs of the same argv (19 rows, every script, hostile
  folders) and the review's cases; the transcoder's count and check read no
  marker, the History names cjxl or djxl per call site, the encoder and the
  recompressor anchor modes 6/7 on the input, an auto run with `--decode` is
  the bit-exact recovery. Every mutation the review found surviving is now
  caught.

## v2.30.0

**Released 2026-11-13.** Supersedes v2.30.0_beta1; the last stable release
before it is v2.29.1, and everything in [v2.30.0_beta1](#v2300_beta1) is in it.
Since the beta: the wizard asks the scripts where each output goes, and eight
fixes for unusual setups (round 83, #655–#662), most found by comparing the
wizard's old answers with the scripts'. What to check:
[upgrading.md](../upgrading.md) (modes 6/7 of the decoder and the transcoder with
an output folder).

- **Changed, internal — the wizard asks the scripts where each output goes.**
  Every script has `_planned_output(src, args)`, the path its run writes for a
  source; each `main()` (and the transcoder's three commands) resolves through
  it, and the wizard's file count and manifest collision check call it with
  the command line that run gets (`_child_plan_args`), next to
  `_planned_sources`, which already answered which files a run takes. The
  transcoder has both now. The wizard's own copy of those rules (its resolver,
  the rename, the jbrd recovery that keeps a JPEG's name, the folders each
  script skips, the transcoder's walk) is gone. Compared on 8 340 cases
  (`tools/verdicts.py`: hostile trees, every direction and conversion type,
  single-file rows, renames, jbrd containers), the old and new answers differ
  only in the five families of #655–#659 below.
- **Fixed — modes 6/7 of the decoder and the transcoder with an output folder
  (#660).** Given an output folder on the command line, or an explicit
  Destination on a manifest row, they anchored the export marker on that
  folder: with a folder above the library that matches the marker
  (`Lightroom_Export`), the outputs went to `Lightroom_Export\16B_TIFF\<the
  library's path>\…`. They now anchor on the input, as the encoder and the
  recompressor do (#601's rule). A manifest row with an empty Destination, or
  one equal to its Source, was never affected.
- **Fixed — the wizard's delete preview and manifest check (#655–#659)** give
  the scripts' own answers: a JPEG → JXL count no longer includes the
  transcoder's own recovered JPEGs (`recovered_jpeg`, `jpeg_recovered`,
  `converted`), which the run skips; a single file in modes 6/7 that the run
  takes nothing from counts 0; a row whose Source is a file, with an empty
  Destination, is checked as writing into that file's own folder (a JXL → JXL
  row on a file next to a row on its folder — the file recompressed twice — is
  now flagged); a rename left in an old preset is no longer applied to the
  directions that never rename (TIFF → JXL, JXL → TIFF, JPEG → JXL), which could
  refuse a manifest over a collision that did not exist; a file of another
  format as a row's Source (a TIFF in a JXL → JXL manifest) is no longer
  checked as if it wrote an output.
- **Fixed — a script's output in a file or a pipe (#661, #662).** stdout and
  stderr are UTF-8 from the first line of each script's `main()`
  (`_utf8_console`), as the log console already was: `--help` redirected to a
  file, a command-line error or one of the transcoder's first messages with a
  character outside the Windows code page (a Japanese folder name in a
  setting, a missing input path with Japanese in it) ended in a traceback, and
  the em dash of every help came out as a cp1252 byte. The transcoder's
  `--help` shows its `EXPORT_JPEG_FOLDER` setting, and a `%` in it (`100%off`)
  raised an error (#662).
- **Changed — the sRGB profile the recompressor builds** (`--output-icc sRGB`,
  and the one it assigns to sources decoded without a profile) has a fixed
  creation date, so a derivative made again on another day carries the same
  `jxlphoto-iccprofile` bytes. The derivative's recipe is the label, never
  these bytes: no derivative is re-derived for it
  ([metadata_written.md](../metadata_written.md#the-icc-copy-jxlphoto-iccprofile)).
- Tests: `tests/test_where_outputs_go.py` (#655–#660, real dry runs for
  #660), `tests/test_utf8_before_argparse.py` (#661, #662) and
  `tests/test_generated_srgb_icc.py` (real codecs); each failed on
  v2.30.0_beta1.

## v2.30.0_beta1

**Pre-release, 2026-11-13.** Superseded by v2.30.0. The last stable release before it is v2.29.1. Faster
metadata writing, a stricter command line, the libjxl version in each output's
history, and three fixes; the files written are the same apart from that
field. What to check: [upgrading.md](../upgrading.md) (flags written in full, a
PNG named `.jpg`).

- **Faster — a file's exiftool commands share one process.** The encoder's
  metadata writes after cjxl (and the reads before them) and the decoder's
  metadata copy run their commands in one exiftool process, separated by
  `-execute`, each with its own exit status (`-echo3`/`-echo4 ${status}`
  markers; a missing marker counts as a failure). An exiftool older than 12.15,
  which does not report a status per command, keeps one process per command;
  the log file says which way a run went, with the exiftool version. The
  encoder's temporary PNG for cjxl is written without zlib compression (16-bit
  photo data barely compresses; it cost 6.5 s of Python per 43 MP photo).
  Measured on 8 varied photos (54 MP in all): encode 12.6 → 6.8 s, decode
  14.2 → 10.5 s; on the 4 largest (146 MP): encode 18.0 → 9.7 s, decode
  21.0 → 18.9 s. A batch of N commands has N × `EXIFTOOL_TIMEOUT` to finish,
  so a hung command is noticed later than one run on its own (a known limit,
  not a change in what is written).
- **Changed — flags are written in full.** The four scripts refuse a shortened
  flag (`--work 4` for `--workers 4`, `--delete-so` for `--delete-source`):
  `unrecognized arguments`, exit code 2, before anything runs. The wizard
  writes every flag in full and refuses a shortened expert flag on its review
  screen; the Windows program and tiff-workflow use none.
- **New — `python jxl_photo.py encode|decode|recompress|transcode ARGS`** runs
  that script as if started directly (its exit code, Ctrl+C and console), with
  the names of the Windows program.
- **New — the History names the libjxl version.** The `SoftwareAgent` of the
  `xmpMM:History` entry every output gains ends with the libjxl version of the
  codec that made the file — `jxl-photo 2.30.0 (…) with libjxl 0.12.0`: cjxl
  for a JXL, djxl for a TIFF, JPEG or PNG decoded from one. The same encode
  record does not always mean the same file in two libjxl versions (0.12
  encodes every distance below 0.05 as 0.05; 0.11 did not). The version comes
  from the `--version` each script already asks once per run, never per file;
  it is left out when unknown. Nothing reads it back; a jbrd container and a
  verbatim copy still gain no History entry.
  ([metadata_written.md](../metadata_written.md#processing-history-xmpmmhistory))
- **Fixed — a PNG named `.jpg` in a lossless JPEG → JXL run (#654).** cjxl
  reads a file by its content, so such a PNG was encoded from its pixels at
  cjxl's own default distance (lossy) by the path that promises a reversible
  archive. Without metadata the result failed the integrity check by chance;
  with EXIF or XMP it was logged as OK, with a `checksums.md5` line, and a
  failure writing its provenance markers was swallowed. Now a JXL without a
  jbrd box from that path is an error for the file: no output, the file stays,
  and the message names `--force-convert`. Nothing was deleted by it: the
  delete gate keeps a JPEG whose JXL has no jbrd box.
- **Fixed — the encoder's memory cap for 16-bit pages of four channels (#653)**
  (RGB + infrared film scans, RGBA): the Python side is budgeted per channel
  (19 bytes per pixel for RGB, 26 for four channels), so a run of such scans
  may start one worker fewer near the memory limit.
- **Fixed before release (#652):** the wizard's count for a JXL → JXL run in
  modes 6/7 read every JXL's markers with exiftool at each redraw of the
  review screen; it counts as v2.29.1 did, without exiftool.
- **Changed, internal.** The wizard asks each script's own parser whether the
  expert flags delete or set the mode, and asks the encoder, the decoder and
  the recompressor which files a run takes (its file count and the manifest's
  collision scan) instead of keeping a copy of their rules; where each file
  goes is still computed by the wizard (the next step). The ten planning-time
  exiftool batch readers run on one engine (`_exiftool_batch`); `setup_logger`,
  the decoder's and the recompressor's JXL finders and the duplicate-output
  abort have one copy in `jxl_photo_common.py`; the manifest's pre-run
  refusals are named steps; pyflakes finds nothing in the six files. Tools for
  this kind of change: `tools/batch_equivalence.py` (every batch reader, old
  against new, on the same exiftool answers) and `tools/verdicts.py` (the
  wizard's counts and collisions, two versions, hostile trees).
- Tests: 4007 tests and the real-photo battery pass (174 checks in 1535 s,
  in folders named with Japanese characters, `[ ]`, a space and `%`). The
  side-by-side comparison of 27 scenarios on real photos against v2.29.1
  found no difference in what the scripts write apart from the History's
  libjxl version (19 bytes more XMP; in a decoded TIFF the camera's EXIF
  preview, stored after the XMP, starts 20 bytes later) and one new line in
  the log file; with the libjxl version switched off, none at all. The
  wizard's transcripts (every screen and child command line, both screens)
  are identical. An independent review of the refactor found no must-fix
  item; its should-fix items are done (#652, #653, four tests that had lost
  their teeth, the log line, a test that failed in a copy without git
  history).

## v2.29.1

**Released 2026-11-13.** Supersedes v2.29.0_beta1, and is the first stable
release since v2.28.0: the common module of the beta, four fixes, and an
internal reorganization that changes nothing in what the scripts do. What to
check: [upgrading.md](../upgrading.md) (the six files).

- **The common module of v2.29.0_beta1** (the section below): the helpers the
  scripts share have one copy, in `jxl_photo_common.py`, next to them.
- **Fixed — yes/no answers (#649).** The plain screen read any answer not
  starting with `n` as a yes on a question whose default is yes (`sair` at
  "Run this job? [Y/n]" ran the job), and `confirm()` read `sim` as a no; the
  Rich screen asked again on `yes` and `sim`. Both now take `y`, `yes`, `s`,
  `sim` and `n`, `no`, `nao`, `não`; Enter is the default and anything else
  asks again. Deleting still needs the typed HHMM token.
- **Fixed — the scripts' DEBUG lines reached no file (#651).** The logger stayed
  at INFO while the file handler was at DEBUG; the 57 debug lines of the four
  scripts (why a delete gate kept a source, which ICC profile was used, why a
  stamp was skipped) now go to the log file. The console is unchanged.
- **Fixed — two of the transcoder's lossy delete gates passed over an unpaired
  result in silence (#650)**: it is now logged as `KEEP (final output
  missing)` and counted, like in the lossless gate. Nothing was deleted by it.
- **Fixed — the recompressor kept a previous run's export marker and folders
  when it ran twice in one process (#648).** Only the test suite and in-process
  callers do that; a real run is a process of its own.
- **Changed, internal — the delete gates and the start of every run have
  names.** Each backend's delete gate is a function of its own (the
  transcoder's two identical lossy gates became one), tested directly on real
  files; each `main()` hands its configuration, its choice of files and, in
  the encoder, its guard over existing outputs to named functions (the
  encoder's `main()` went from 1 175 lines to 614). Every move was checked to
  be only a move (`tools/move_check.py`: same statements, every variable passed
  in and out). A result status the end-of-run count does not know now counts
  as an error instead of being left out. The encoder's `--help` explains
  `--mode` and `--workers`.
- New tools for this kind of change: `tools/side_by_side.py` (the same 27
  scenarios on real photos with two versions, compared file by file, tag by
  tag and log line by line), `tools/wizard_transcripts.py` (the wizard's
  screens and child command lines, both screens, two versions),
  `tools/move_check.py` and `tools/mutate.py` (mutation tests on a copy).
- Tests: 3816 tests and the real-photo battery pass (174 checks in 1533 s, in
  folders named with Japanese characters, `[ ]`, a space and `%`). The
  side-by-side comparison of 27 scenarios against v2.29.0_beta1 found no
  difference in what the scripts write, apart from the new DEBUG lines in the
  log file.

## v2.29.0_beta1

**Pre-release, 2026-11-12.** Superseded by v2.29.1. The last stable release before it is v2.28.0. An internal
change with one thing to know: the scripts now need `jxl_photo_common.py`
next to them. What to check: [upgrading.md](../upgrading.md).

- **Changed — the helpers the scripts share have one copy, in
  `jxl_photo_common.py`.** 135 functions and 22 constants that were repeated
  in two to five scripts (the box and codestream readers, the ICC and PNG
  helpers, staging, the disk-full abort, the provenance proofs, the
  xmpMM:History entry, the subprocess and exiftool runners, the pixel
  verification) moved there unchanged; each script binds them by name. The
  settings stay at the top of each script, and so does everything a script
  does on its own (`main`, the parsers, the conversion itself). The five
  scripts went from 46 104 lines to 37 828, plus 3 378 in the new file.
- **A script loads the copy in its own folder** and refuses to start without
  it, or with one of another version: run directly, it prints one line
  (`jxl_photo_common.py is missing next to jxl_tiff_encoder.py: copy every
  file of the release into the same folder`) and exits. The wizard's version
  check lists the file with the scripts.
- **No change in behaviour is intended.** Every moved function was compared
  with every copy it replaced in v2.28.0 (413 copies, no difference in logic),
  and apart from the move each script is statement for statement the v2.28.0
  one. Same command lines, settings, output and metadata; the History entry
  still names the script that wrote the file.
- Tests: `tests/test_common_module.py` (one copy of each helper, no setting
  and no script-owned name read in the common module, a script loads the
  common module of its own folder — in a folder named with Japanese, `[ ]`,
  a space and `%`). 3700 tests and the real-photo battery pass (174 checks),
  the battery also through the Windows program with the six files.
- A test-isolation fix on the way: a recompressor run with `--resize-long`
  inside the test process no longer leaves its derivative state to the next
  test.

## v2.28.0

**Released 2026-11-11.** Supersedes v2.27.1. The smaller findings of the
same sweep, all decided as "fix" (round 80, #642–#647): edge cases of what is
carried into a master and into its copies, and one path bug the new tests
found. No delete gate changes; nothing here deleted or damaged a file. What
changes on an existing command line: [upgrading.md](../upgrading.md).

- **Changed — the Photoshop image resources of a TIFF are carried when small (encoder, #643).** Tag 34377 was skipped outright, so a TIFF → JXL → TIFF round trip dropped it. It now follows the IPTC block's rule: a block of 4 KB or less rides in a `jxlphoto-tifftag:34377` token and comes back byte for byte (on the test set, 7 of 13 blocks: a 28-byte caption digest written by SilverFast, VueScan and others); a larger one — a Lightroom or Photoshop TIFF keeps a preview and print settings there, 5 KB to 540 KB measured — is left out, counted in one line at the end of the run, and a file whose block holds saved paths is named in a warning. Its size never keeps a TIFF from being deleted. An IPTC block that exists only inside it (Sony's Edit) is copied into the XMP like the IPTC tag's (`_iptc_stream`).
- **Changed — JPEG and PNG copies no longer carry the `jxlphoto-tifftag` markers (transcoder, #646).** Only the decoder reads them; they are the IPTC block, the Photoshop block and a scanner's private tags in hex. A JXL copy made by the recompressor keeps them.
- **#642 — no copy is made of a camera TIFF's own thumbnail page (recompressor, transcoder).** NX Studio and Fuji Hyper Utility write a 160 px thumbnail as a second page without the reduced-image flag; it is archived as `<name>_page1.jxl` so the TIFF comes back whole, and a resize/sharpen/colour run made a copy and a JPEG of it. A page other than the first that is at most 160 px on its long side now gets no derivative.
- **#644 — the padding Windows Photos reserves in a TIFF (tag 59932, 2 060 zero bytes) is not carried** (it became a 4 KB marker).
- **#645 — a lossy JXL and a JPEG/PNG made from an Ultra HDR JPEG no longer carry the XMP that announces a gain map** they do not hold (`hdrgm:Version`, the container directory).
- **#647 — a resized, sharpened or colour-converted JPEG/PNG in a folder named like `100%off` works.** ImageMagick formats the name it writes like printf (`%d`, `%o`, `%x`), so the write failed with "No such file or directory"; every path it writes is escaped now, in the four scripts (`_magick_out_path`).
- Tests: `tests/test_sweep_fixes_261111.py` (real codecs, exiftool and ImageMagick, in folders named with Japanese, `[ ]`, a space, parentheses, with and without `%`): 42 checks, 39 of them failing on v2.27.1. The real-photo battery's folder is now named `… 100%off %d`, and it checks each of the six on the real files.

## v2.27.1

**Released 2026-11-11.** Superseded by v2.28.0. Supersedes v2.27.0. Hardening for the lossy
JPEG → JXL conversion (round 79, #641), found by running the scripts on real
files of kinds the test fixtures did not have. The lossless transcode, the
default for JPEGs, was never affected. What changes on an existing command
line: [upgrading.md](../upgrading.md).

- **#641 — a lossy JPEG → JXL never deletes a JPEG whose HDR gain map the JXL does not hold (transcoder).** Recent phones write an HDR photo as a standard JPEG followed by a second, smaller image, the gain map (Android's Ultra HDR, ISO 21496-1, Apple's). cjxl encodes the first image of the file, so `--force-convert --from-jpeg` at a distance above 0 gives a JXL with the standard picture only; nothing said so, and with `--delete-source` the JPEG, the only copy of the gain map, was deleted (measured on copies of a Xiaomi 17T Pro JPEG: 459 KB). The transcoder now reads the JPEG's own APP1/APP2 segments for the marks of a gain map (`_jpeg_gain_map`: the `hdrgm` namespace, the ISO 21496-1 segment, Apple's auxiliary type; the rest of the file only when an MPF index announces more images; no exiftool run), warns per converted file (`HDR gain map not carried`) and keeps the JPEG in both lossy delete gates, on the first run and on a later `--delete-skipped` one (`KEEP (the JPEG carries an HDR gain map …)`). A JPEG that cannot be read for the check is kept. A camera's MPO (preview images) has no gain map and is deleted as before; a `jbrd` output holds the whole JPEG and is not judged. The gain map is not carried into the lossy JXL: the format has a box for it (`jhgm`), cjxl and djxl have no option to write or apply one. See [behavior_and_limitations.md](../behavior_and_limitations.md#a-jpeg-with-an-hdr-gain-map-converted-lossy-to-jxl).
- **The way out of maker notes exiftool cannot rewrite is named for every wording (transcoder, completes #639).** A lossy JPEG → JXL of such a JPEG is an error by design, and its message names `--force-transcode` — but only for `Maker notes could not be parsed`. An HTC Desire 626 JPEG gives `Bad MakerNotes offset for …`, a cut-down copy of its block `Overlapping MakerNotes values`: any failure that names the maker notes gets the hint now. Nothing was deleted either way.
- The real-photo battery reads more real files: camera JPEGs as shot (three-image MPOs with Orientation 6 and 8, eight more makers), lab scans, gray JPEGs with a profile or an odd sampling factor, more colour profiles, PNG structures from phones and screenshots, camera TIFFs with an unflagged thumbnail page, and TIFFs the encoder refuses (1-bit, CMYK). All of them passed as they were, the two items above aside.
- Tests: `tests/test_gain_map_delete_gate.py` (real codecs and exiftool, in a folder named with Japanese, `[ ]`, a space, parentheses and `%`): 17 checks, 14 of them failing on v2.27.0; five more in `tests/test_lossy_jpeg_malformed_metadata.py`, three failing on v2.27.0.

## v2.27.0

**Released 2026-11-11.** Superseded by v2.27.1. Supersedes v2.26.1. Two additions for TIFF archives
(the IPTC block, a sync that compares the content) and one fix for lossy
JPEG → JXL (round 78, #638–#640). What changes on an existing command line:
[upgrading.md](../upgrading.md).

- **New — a TIFF's IPTC data reaches the master and comes back (encoder, #640).** A JXL has no IPTC box and the encoder copied only `-exif:all` and `-xmp:all`, so a field held only in the IPTC block (TIFF tag 33723) was not carried: two SilverFast scans of the test set had their capture date nowhere else, and their masters had no date. Two layers now. (1) The IPTC fields are copied into the XMP where the XMP does not hold them (`IPTC_TO_XMP_FILL`, 15 fields: keywords, caption, by-line, title, copyright, headline, location, credit, source, instructions, date created; exiftool's `-wm cg`, so an existing field or list is never replaced). Nothing is written into the EXIF: the IPTC has a date, not a time. (2) The block itself rides in a `jxlphoto-tifftag:33723:7:<hex>` marker and the decoder writes it back on page 0: the bytes of the tag are the original's (the tag's declared type becomes UNDEFINED; exiftool writes it as a LONG array with the same bytes in both byte orders). The block has its own 4 KB limit: a larger one is left out with a log line and no longer costs the page its other private tags (SilverFast's), and a page whose own private tag is too large to carry (Affinity Photo's document) still keeps its IPTC block. One more exiftool call per file, only for a TIFF whose first page has the tag. Measured on the 105 TIFFs of the test set: 68 have an IPTC block (every Capture One export; 16–208 bytes), and the copy adds a field to two of them — the two scans; for the others the XMP already holds everything. The marker travels with the XMP into recompressed copies and into a JPEG/PNG the transcoder decodes, like SilverFast's. `--strip` keeps neither layer. `docs/metadata_written.md` has the table.
- **Changed — the encoder's smart sync compares the content, not only the date (#638).** `--sync` (and the default sync) re-encoded any TIFF newer than its JXL; a TIFF restored from a backup has a new date and the old bytes, and with a larger `--distance` than the master's the run replaced a good master by a worse one (measured: a lossless 247 181 B master became 9 301 B). The master records the sha256 of its TIFF (`jxlphoto-srcsum`); before the plan is judged, the run compares it with each newer TIFF (`Sync: K of N newer TIFF(s) are the same bytes — kept as up to date`) and skips the equal ones (`SKIP (sync: same TIFF bytes, JXL kept)`). A split multi-page TIFF is skipped as a whole. Nothing is written, the master's date included (the recompressor's sync compares it with its copies'), so each run reads those TIFFs again until they are re-saved or re-encoded. A master without a readable srcsum is judged by the date alone, as before; `--overwrite` remakes a master on purpose; `--delete-skipped` still needs its own proof (path and content).
- **#639 — a lossy JPEG → JXL of a JPEG with a malformed EXIF was an error (transcoder).** `--force-convert --from-jpeg` at a distance above 0 lets cjxl copy the EXIF as a block, and exiftool then refuses every write to that JXL. For a broken IFD1 (an HDR program's JPEG, say) the file gets one retry: cjxl again with `-x strip=exif`, the EXIF written fresh from the JPEG, and an output whose EXIF did not arrive is an error. Only a first encode that is proven upright is retried (cjxl keeps the JPEG's orientation in the codestream, and the second encode would lose it): a rotated JPEG, or one whose orientation cannot be read, is an error that names `--force-transcode`. Maker notes exiftool cannot parse stay an error by design, now with the same way out in the message. Never `-m`. The same family as #631, in the other direction.
- `docs/behavior_and_limitations.md` gained "Known limits, by design" (three limits that stay: the recompressor and outputs of JXLs without a marker, the decoder's `--overwrite`, leftovers in the staging folder after a kill).
- Tests: `tests/test_iptc_to_xmp.py`, `tests/test_sync_same_bytes.py` and `tests/test_lossy_jpeg_malformed_metadata.py` (real codecs and exiftool, in folders named with Japanese, `[ ]`, a space, parentheses and `%`; the IPTC copy also in a folder without `%`, where it takes another route): 63 checks, 57 of them failing on v2.26.1. The real-photo battery checks the IPTC block of every fixture TIFF that has one, the capture date of the scans, and the lossy conversion of every JPEG structure (158 checks).

## v2.26.1

**Released 2026-11-10.** Superseded by v2.27.0. Supersedes v2.26.0. The should-fix list of the
v2.26.0 review (round 77, #636–#637); hardening that closes edge cases, no
command line changes.

- **#636 — a JXL made from a rotated JPEG is shown the right way up even without `jxlinfo` (decoder, transcoder, recompressor).** The codestream orientation was read only through `jxlinfo`; without it on PATH a JPEG, PNG or TIFF decode copied the EXIF Orientation over pixels djxl had already turned (the picture turned twice), the original-orientation JPEG came out upright, and a recompression recorded no `jxlphoto-orientation`. When `jxlinfo` cannot answer, the orientation is now read from the codestream header in Python (`_header_orientation`: the signature, the SizeHeader and the first ImageMetadata fields, from a bare codestream or the `jxlc`/`jxlp` boxes of a container — cjxl's JXLs of JPEGs put only 6 bytes in their first `jxlp`). Identical in the three scripts; checked against `jxlinfo` on 8 orientations, jbrd and pixel re-encodes, bare codestreams, a split header and toolkit masters, and in the real-photo battery on every JXL it writes. The `jxlinfo` warning now names only the float/animation check it still skips.
- **#637 — PNGs and turned-back JPEGs keep the camera's `InteropIndex`/`InteropVersion` (transcoder).** These are exiftool's "unsafe" tags, which `-exif:all` does not copy; a PNG used to get them through djxl's own EXIF chunk (removed by #630), and a JPEG through ImageMagick (the original-orientation route, resized or sharpened copies) lost them. They are now copied by name, and cleared on an `--icc-profile`/`--to-srgb` output, where `R98`/`R03` would name the source's colour space. The metadata container used for a path with `%` (#550, all four scripts) is written with `-unsafe`, or it left them out before any copy.
- One exiftool run less per JXL → JPEG: the transcoder looks for the `jxlphoto-orientation` token in the plain XMP box before asking exiftool (`_xmp_box_mentions`; a Brotli-compressed XMP box still goes to exiftool). Measured 0.18 s per file.
- `tools/ui_tour.py` runs a copy of the five scripts in its own folder, so the repository's `manifests/` folder (gitignored, local files) no longer changes what a screen shows.
- Tests: `tests/test_should_fix_261110.py` (real codecs, in a folder named with Japanese, `[ ]`, a space and `%`): 18 checks, 15 of them failing on v2.26.0. The real-photo battery compares the header reader with `jxlinfo` on every JXL it writes (152 checks).

## v2.26.0

**Released 2026-11-10.** Superseded by v2.26.1. Supersedes v2.25.3. One new behaviour (the JPEG of
a rotated JPEG's archive keeps its original orientation) and the fixes left
open after v2.25.3 (round 76, #630–#635); most close rare cases. What changes
on an existing command line: [upgrading.md](../upgrading.md).

- **New — a JPEG decoded from the JXL of a rotated JPEG comes back as the camera wrote it (transcoder).** cjxl keeps a JPEG's pixels in the order the camera stored them and puts the EXIF Orientation (2–8) in the JXL's codestream; djxl turns the pixels upright, so v2.25.3 wrote such a JPEG upright with Orientation 1 (#623). With `JPEG_ORIENTATION = "original"` (the default; `--jpeg-orientation`, the settings overlay, the wizard's `[a]` screen) the JPEG gets its stored pixel order and its original EXIF Orientation back: ImageMagick applies the exact inverse permutation (`_UNROTATE_MAGICK`, checked against `-auto-orient` for the 8 values) on a 16-bit intermediate, and forces 4:4:4 when that route was taken only for the turn (ImageMagick drops to 4:2:0 below quality 90; djxl stays at 4:4:4 — measured −2 ssimulacra2 points otherwise). Measured on 21 real JPEGs turned back, quality 95: on average within 0.1 ssimulacra2 point of the upright JPEG (−0.56 to +0.52), size within 2 %. `"upright"` is what v2.25.3 wrote. A PNG and the decoder's TIFF stay upright. Without ImageMagick the JPEG comes out upright with a warning. A resized derivative swaps its width and height for the quarter turns.
- **New token `jxlphoto-orientation:<n>` (recompressor).** A re-encode turns the pixels upright and its codestream says 1, so the recompressor records the JPEG's orientation once in `dc:Relation` (re-encodes and derivatives; never in a jbrd container or a verbatim copy). The decoder and the encoder carry it like any other value; the transcoder reads it for `JPEG_ORIENTATION` and never leaves it in a JPEG or PNG. `docs/metadata_written.md` lists it.
- **#630 — JXL → PNG of a JXL made from a JPEG with EXIF and no XMP failed (transcoder)** — the usual camera JPEG (7 of the 23 JPEG structures of the test set). djxl writes its own copy of the EXIF into the PNG as a `Raw profile type exif` text chunk, and exiftool stops on such a PNG (`IFD0 pointer references previous IFD0 directory`). Those chunks are now removed from a PNG djxl wrote directly, before the metadata is copied from the JXL: one `eXIf`, one XMP, no `-m`.
- **#631 — JXL → JPEG/PNG of a JPEG with a malformed EXIF failed (transcoder)** (a broken IFD1, say): the codec carries that EXIF into the output as a block and exiftool cannot rewrite it. When the copy fails on a JPEG, the EXIF/XMP/IPTC segments the codec wrote are dropped and the copy runs once more from the JXL; a second failure is still the file's error (#571). Dropping them always would cost the 2–3 tags `-exif:all` does not copy (InteropIFD).
- **#632 — `JXLPHOTO_SETTINGS` naming a file that does not exist** ran with the script's own settings and not one line in the log (all four backends). The log's `Script settings overlay:` warning now names the path.
- **#633 — `jxlinfo` in the wrapper's dependency check** (`jxl_photo.py`): the status bar shows `[⚠] cjxl/djxl (jxlinfo missing: …)` when it is missing; the README's install steps name it.
- **#634 — XMP `tiff:Orientation` is removed where the EXIF Orientation is reset to 1** (transcoder, decoder, recompressor): Lightroom writes that mirror, and a reader that prefers it would turn the upright pixels again. In the decoder the removal rides on the last exiftool call, after the XMP block copy.
- **#635 — derivatives and colour conversions of a source with the standard sRGB profile failed (transcoder, recompressor)** — the profile Windows, most cameras and phones embed (10 of 136 files in the test set). Reading a PNG, ImageMagick 7.1.2 replaces a profile it recognises as a standard sRGB one by an sRGB chunk, and writing one it does the same, so `magick could not extract the source ICC profile` (a JXL made from a JPEG: resize, sharpen, `--to-srgb`/`--icc-profile`, the recompressor's derivatives) or `ImageMagick wrote the converted image without its ICC profile` (an sRGB TIFF master: the recompressor's resize, the transcoder's resized PNG). The decoded PNG's profile is now read from its chunk (`_png_iccp`, identical in the two scripts) and assigned explicitly, and ImageMagick is told to keep the `iCCP` (`png:preserve-iCCP`). Derivatives of masters with other profiles are unchanged: a ProPhoto and an AdobeRGB master gave byte-identical pixels and profiles before and after (resize to JPEG/PNG, `--to-srgb`, the recompressor's resize and `--output-icc sRGB`). Since v2.3.0.
- **New, off by default — the decoder's `--exiftool-ignore-minor` (`EXIFTOOL_IGNORE_MINOR`).** exiftool copies an EXIF whose maker notes it cannot parse (an old phone's JPEG) into a TIFF and then refuses every later write to that TIFF; such a file stays an ERROR by default, and the end of the run now lists it and names the flag. With the flag exiftool runs with `-m` and carries that block over as it is, unchecked (`METADATA WRITTEN UNCHECKED (-m)` per file). Refused together with `--delete-source` (exit 2), never taken from the settings overlay, and `-m` reaches exiftool only from the decoder with the flag on.
- One `jxlinfo` run per file (a small cache keyed by path, size and time; the recompressor asked up to three times).
- The real-photo battery needs `jxlinfo` on PATH and checks rotated JPEGs through every tool, every JPEG structure to PNG and JPEG, layered and 12-bit TIFFs, float/animated JXLs and a locked output (151 checks).
- Tests: `tests/test_open_items_261110.py` and `tests/test_orientation_261110.py` (real codecs, in a folder named with Japanese, `[ ]`, a space and `%`): 65 checks, 47 of them failing on v2.25.3 (the others are controls: the bit-exact recovery, a TIFF → JXL → JPEG chain, a verbatim jbrd copy, profiles ImageMagick does not recognise).

## v2.25.3

**Released 2026-11-10.** Superseded by v2.26.0. Supersedes v2.25.2. Fixes from a bug sweep of
v2.25.2 (round 75, #620–#629); most close rare cases. A few existing command
lines now keep a source, or end with exit code 1, where they used to delete or
report success ([upgrading.md](../upgrading.md)).

- **#620 — a TIFF with Photoshop layers (tag 37724), or with a private tag too large to carry, is never deleted (TIFF encoder).** A JXL has no place for layers, and exiftool does not copy that tag: the master holds the flattened image only. Both tags were skipped before the "private tags are not kept" warning, and no delete gate looked at them, so `--delete-source` removed the only copy of the layers without a word. The JXL is still written; the TIFF is now kept (`KEEP source (Photoshop layers …)`, also under `--delete-skipped`, and listed by a `--dry-run` with `--delete-skipped`). The same goes for a private tag over `PRIVATE_TAG_MAX_BYTES` (Affinity Photo stores its whole document in one). Tag 34377 (Photoshop paths and resources) on its own does not block. There is no flag to release such a TIFF.
- **#621 — a 10/12-bit (or 1/2/4-bit) TIFF is refused (TIFF encoder).** tifffile hands those samples over unscaled in a 16-bit (8-bit) array, so the master was 16 times darker than the photo, and `--verify-roundtrip` passed because both sides held the same numbers. Such a file is now an error (`Unsupported TIFF bit depth: 12 bits per sample`), like the photometrics the encoder already refuses; the TIFF stays. A master an earlier version wrote from such a TIFF is never taken as its archive: `--delete-skipped` keeps the TIFF (the review of the fix found that path still deleting).
- **#622 — a float, deeper-than-16-bit or animated JXL is not deleted by a decode that cannot hold it (decoder, transcoder).** A decode to TIFF is 16-bit integers and one frame; a decode to a 16-bit PNG is 16-bit integers (the PNG keeps an animation's frames). The decoder's and the transcoder's delete gates now ask `jxlinfo` what the JXL holds and keep it (`KEPT … holds floating-point samples`). Without `jxlinfo` the gates behave as before. JXLs written by the toolkit are never any of these.
- **#623 — a JXL made from a rotated JPEG comes out upright (transcoder, decoder, recompressor).** cjxl writes a JPEG's EXIF orientation into the codestream and keeps the tag; djxl applies the codestream's orientation, and the scripts then copied the tag onto the turned pixels, so a viewer turned the picture a second time (JPEG, PNG, TIFF, and the recompressor's re-encodes and derivatives). The copied `IFD0:Orientation` is now set to 1 when the codestream carries an orientation (`_orientation_reset_args`, read with `jxlinfo`, identical in the three scripts). The bit-exact JPEG recovery, the recompressor's verbatim copy and a TIFF → JXL → TIFF chain (whose codestream orientation is 1) are unchanged. XMP `tiff:Orientation` is left as it is. Measured on 20 copies of real JPEGs given Orientation 6: v2.25.2 turned all 20 twice (JPEG and TIFF), v2.25.3 none.
- **#624 — a move out of staging that fails is an error (TIFF encoder, decoder, transcoder).** When the finished output could not be moved over the old one (a viewer or an antivirus holding it open), the log said `MOVE FAILED` but the file still counted as done: `0 errors`, exit code 0, the old file under the final name. It is now an error for the file, the run exits 1, and the source is kept, as the recompressor already did. The next `--sync` does the file again.
- **#625 — the wizard's JXL → JXL job follows the recompressor's `ON_DOWNGRADE`, `ON_REGENERATION` and `ON_SCAN`** (`jxl_photo.py`). It sent `--on-downgrade copy --on-regeneration convert --on-scan copy` over the script's settings and the settings overlay. Only `ask`, which is a silent skip on the wizard's pipe (#347), becomes the wizard's own default.
- **#626 — a preset without `last_effort`, `last_quality` or `last_distance` replays with the child script's own setting** (`jxl_photo.py`), not with `7`, `95` or `0.1`; a missing `last_workers` takes the wrapper's default workers. Completes #538. The "Last job" panel shows the values the run will use.
- **#627 — the Script settings screen says which values a wizard job sends itself** (workers, effort, JPEG quality, export marker, TIFF → JXL distance): for those, a script's own setting counts when the script is run directly.
- **#628 — the transcoder's staging `checksums.md5` message** no longer suggests re-running: a new run starts with an empty staging checksums file, so the line has to be moved first.
- **#629 — IPTC (IIM) is not carried into a JXL** (docs only): exiftool cannot write it there, so keywords or captions that exist only in IPTC are not in the master; EXIF and XMP are. The lossless JPEG archive keeps everything. `docs/metadata_written.md` and `behavior_and_limitations.md` say so; converting IPTC to XMP is a separate change.
- `jxlinfo` comes with cjxl/djxl in the libjxl zip (and in jxl-photo-exe). Without it on PATH a run warns once and #622/#623 behave as before.
- Tests: `tests/test_bug_sweep_261110.py` (real codecs, in a folder named with Japanese, `[ ]`, a space and `%`): 31 checks, 24 of them failing on v2.25.2 (the other seven check that normal runs still write, delete and keep their orientation).

## v2.25.2

**Released 2026-11-10.** Superseded by v2.25.3. Supersedes v2.25.1. Fixes that close edge cases; one
existing command line stops instead of replacing a file (#616, see
[upgrading.md](../upgrading.md)).

- **#615 — two runs at once writing one output file (JPEG transcoder, TIFF encoder, recompressor).** The overwrite guards judged an output once, when the run planned it, and the swap came later. Two runs started together whose different sources map to one output file (two sibling folders of one `_EXPORT` in mode 6, two folders flattened into one in mode 2) both found the path free; the second replaced the first one's archive after that run had verified it and, with `--delete-source`, deleted its source. Each run now records what every planned output looked like (absent, or its size and time) right before judging it, and checks again right before the final rename: a file that appeared or changed meanwhile is left alone, the file is an error, its source is kept and the run ends with exit code 1. An output planned as absent is renamed without replacing on Windows, so nothing that appears in the last instant is replaced either. Out of staging, the move still takes one file's copy time after the check (as the decoder's #560 guard). Helpers `_record_planned_outputs`, `_output_changed_since_planned`, `_swap_into_place`, identical in the three scripts (a test compares them); the encoder's in-place record rewrite (`--restamp-then-sync`, the adopt stamp) refreshes the record so the same run can still re-encode that master.
- **#616 — a lossy JXL → JPEG/PNG decode with `--sync` replaced a same-named JPEG/PNG without a `jxlphoto-src` marker** (the camera's own JPEG beside the master: always older, so `--sync` always fired). Every JPEG/PNG this decode writes carries the marker, so a marker-less one is not a file the tool converted. It is now refused, like the decoder's original TIFF masters: listed as a failure, exit 1, the file untouched. `--overwrite` replaces it; `--no-overwrite-guard` does not lift the refusal. Derivatives (`--resize-*`, `--sharpen`) keep their own rule, and deleting runs in a folder-collapsing mode already refused such a file.
- **#617 — every script flushes an output to disk before deleting its source.** The delete gates read the output back through the OS cache; a power cut right after the delete could leave the delete recorded and the output's data not written. Every delete gate (the transcoder's three, the encoder's, the decoder's, the recompressor's) now calls `os.fsync` on the output first (`_flush_to_disk`, identical in the four scripts); a flush that fails keeps the source — so does a read-only output, which cannot be flushed (the reason is logged).
- **#618 — the recompressor's delete gate notices an output replaced after its promotion.** It trusted "promoted by this run" plus the integrity check, so a valid JXL of another photo that another run put there afterwards certified the delete. The output's size and time are now recorded right after the promotion, and the gate keeps the source when they changed.
- **#619 — two messages that pointed at the wrong problem (JPEG transcoder).** A JPEG that disappeared before the delete gate (another run deleted it) was reported as "djxl --reconstruct_jpeg does not reproduce this JPEG; run --repair-jbrd"; it is now "the source no longer exists … nothing to delete". A damaged (truncated) output that a run refuses to write over was reported as another source's; it is now "the existing output is DAMAGED … delete it and re-run". Only the wording changes.
- **The wizard refuses `[D]` at once for a lossy JXL → JPEG**, with the reason, and goes back to the mode list; before, it asked both delete confirmations and refused at the review.
- Tests: `tests/test_review_261110.py` (real codecs, in a folder named with Japanese, `[ ]`, a space and `%`): 27 checks, 25 of them failing on v2.25.1.

## v2.25.1

**Released 2026-11-08.** Superseded by v2.25.2. Supersedes v2.25.0. Fixes; no command line changes.

- **The new-release notice survives a closed window** (`jxl_photo.py`). Since v2.23.0 the daily GitHub lookup ran in a background thread and the menu waited half a second for it; a later answer was applied (and saved) only when the menu was drawn again. The lookup asks twice in a row (jxl-photo, then jxl-thumb when it is installed), about 0.5 s each, so the answer usually came late — and the usual run goes straight into a job and ends with the window closed: the answer was never kept, and the next day started over. Now the thread keeps the answer itself (`ConfigManager.save_update_answer`: only the three update keys are rewritten in the file on disk, under a save lock shared with `save_config`, so a preset saved meanwhile is never lost), and the next start shows it at once with its date (`Checked by an earlier run on 2026-11-08; D in the menu checks again.`). No answer from GitHub (no network, a timeout) no longer counts as the day's check: the next run asks again. `D` in the menu checks the dependencies and asks GitHub now (`_update_check_now`), whatever was asked today; it respects `check_for_updates = false` and `JXLPHOTO_NO_UPDATE_CHECK`.
- **#613 — the JPEG transcoder checks `TEMP_DIR` before the run.** The other three backends create it up front; the transcoder did not, and a `TEMP_DIR` pointing at a folder that did not exist failed every file mid-run at its first temp file. Now it is created like in the others, and the script-set staging folder (`TEMP2_DIR`) is checked too; a path that cannot be a folder is a usage error (exit 2).
- **#614 — a dry run with a missing `TEMP_DIR` (all four scripts).** A dry run creates no folders, so it only checked that an existing `TEMP_DIR` is a folder — but its planning reads write their exiftool argfiles there. With the folder missing every marker read failed; the run failed closed, but the encoder reported a good master as belonging to a different file. The dry run now stops first and names the cause (exit 2), still creating nothing. The check is one helper, `_work_dir_problem`, parity-pinned in the four backends.
- Tests: `tests/test_work_dir_check.py` (the four scripts run for real in a Japanese/`[ ]`/space/`%` folder; seven of its checks fail on v2.25.0) and `tests/test_update_check.py` (ten new checks, all failing on v2.25.0).

## v2.25.0

**Released 2026-11-06.** Superseded by v2.25.1. Supersedes v2.24.0. Two things change in what the
scripts write ([Upgrading](../upgrading.md#v2250-the-tiffs-byte-order-is-kept-a-new-jpeg-quality-redoes-the-jpeg-copies)):

- **The TIFF's byte order is kept end to end.** Until v2.24.x the encoder
  forced every master's EXIF to little-endian (`-ExifByteOrder=Little-endian`,
  a line from the first version, with no reason recorded), and every copy
  came out big-endian: the recompressor and the transcoder copy the tags with
  `-tagsfromfile … -exif:all` into a file without EXIF, and exiftool writes a
  new EXIF block big-endian. Measured on a Capture One master: TIFF II,
  master II, sRGB copy MM, phone JPEG MM; on a SilverFast scan (MM): master
  II. Now:
  - the master keeps the TIFF's order (`-ExifByteOrder=` read from the TIFF's
    first two bytes, `_tiff_byte_order`; set explicitly, since exiftool also
    writes a new block when no raw one could be extracted);
  - every copy keeps its source's (`-ExifByteOrder<ExifByteOrder` in the same
    `-tagsfromfile`, recompressor and transcoder);
  - the decoder writes the TIFF in the master's order (`byteorder=` of
    tifffile's writer, from the JXL's Exif box header, `_jxl_exif_byteorder`;
    the JPEG-preview rewrite keeps the TIFF's).

  The EXIF's contents do not change, only how its numbers are stored; every
  reader takes both (IrfanView, Explorer and exiftool checked on MM files).
  The pixel record (`jxlphoto-pixsum`) was already order-independent.
  Masters written before stay little-endian: their original order was not
  recorded.
- **A JPEG copy records its quality.** The transcoder's derivative recipe
  ends with the JPEG quality (`jxlphoto-derived:sRGB@long2048+screen/q70`),
  and `_recipe_changed` compares it: a new quality, higher or lower, redoes
  the JPEG on the next sync, like a new size or sharpening. A recipe without
  a quality (every JPEG written before) is kept — its quality is unknown, and
  an update must not redo every phone JPEG. A PNG copy records none.
- Two comments in the encoder brought up to date (the distance levels of
  `CJXL_DISTANCE`; a deleting run, not only mode 8, keeps a TIFF whose pages
  were dropped).
- Tests: `tests/test_exif_byte_order.py`, real codecs and exiftool in a
  hostile folder: an MM and an II TIFF through master, sRGB copy, resized
  JPEG and decoded TIFF; q70 kept on a second run, q80 re-derived, an old
  recipe without a quality kept. Four of them fail on v2.24.0. The battery
  checks that its SilverFast scan (MM) keeps its order in the master and the
  decoded TIFF.

## v2.24.0

**Released 2026-11-06.** Superseded by v2.25.0. Supersedes v2.24.0_beta1 and v2.23.0. Two defaults
change: where the encode record is shown, and 8-bit TIFFs at low distances
([Upgrading](../upgrading.md#v2240-8-bit-tiffs-are-archived-lossless-at-d01-and-below-the-encode-record-leaves-the-title)).
Everything in [v2.24.0_beta1](#v2240_beta1), and:

- **The encode record leaves the Title.** Windows Explorer shows XMP
  `dc:description` as a photo's Title (checked through WIC and the Shell
  property system), so every master showed `gen=1 | cjxl d=0.05 e=9` as its
  title, and a caption written in Capture One got the chain glued to it.
  The record now ends the `Parameters` of the `xmpMM:History` entry each
  write already appends (`jxl_tiff_encoder: from image/tiff to image/jxl |
  gen=1 | cjxl d=0.05 e=9`) — the whole chain up to that write, in the same
  text as before, so the lineage rules are unchanged. `ENCODE_TAG_MODE` /
  `--encode-tag` (encoder, recompressor) now only chooses a visible copy:
  `history` (new default: none), `comment` (XMP `exif:UserComment`,
  Explorer's Comments), `title` (the old `dc:description` copy), `software`
  (EXIF Software); `xmp`, the old default, means `history`; `off` writes
  `| no encode record` so an older entry's record is not trusted again.
- **Files written before are read as they are.** The readers
  (`_history_record`, then dc:description / Software) see the record of an
  older master where it is, so the downgrade and regeneration guards keep
  working on the whole archive; the next output made from such a file
  carries its chain in the History (and, by default, a Title without it).
  Nothing has to be re-archived. A TIFF decoded from a new master carries
  the History, so re-encoding it still counts `gen`.
- `--strip` keeps one History entry with the record (it wrote it in
  `dc:description` before). The wizard's "Encode record" options list the
  new values.
- **The menu says when jxl-thumb has a newer release.** The daily release
  check also looks up jxl-thumb's latest release when jxl-thumb is installed,
  and compares it with the version of the DLL Windows uses (its file version,
  read without loading it); an older one adds a line and `T` opens the
  releases page. Off with the release check.
- Tests: 26 new real-exiftool/real-codec ones in a hostile folder (legacy
  master read and migrated, guards reading the History, decoder round trip,
  `off`, origin), all failing on the beta; the battery reads the record
  wherever it lives and checks a caption comes out alone in the Title.

## v2.24.0_beta1

**Pre-release, 2026-11-06.** Superseded by v2.24.0. One default
changes for 8-bit TIFFs.

- **8-bit TIFFs are archived lossless at low distances** (encoder,
  `EIGHT_BIT_DISTANCE = "auto"`, `EIGHT_BIT_LOSSLESS_UP_TO = 0.1`,
  `--eight-bit-distance`). Measured on 40 photos (20 Z7+Z8, 10 Zf, 10 D700):
  an 8-bit TIFF's lossless JXL is a quarter of a 16-bit one's (43 MB at
  45 MP), `d=0.05` comes out larger than it (47 MB) and `d=0.1` only ~24%
  smaller (33 MB). So an 8-bit TIFF that is not a film scan is encoded
  lossless when the run's distance is 0.1 or less, at the run's distance
  above it; `same` turns it off, a number gives 8-bit TIFFs their own
  distance. Decided per TIFF at planning time like `SCAN_DISTANCE` (page 0's
  BitsPerSample ≤ 8), so the encode, the `cjxl d=` record, the verification,
  the delete gate and the memory cap see the same distance. The run counts
  them before the first encode and in the summary; a `KEEP` on a master
  archived at the run's distance before names `--eight-bit-distance same`.
  Film scans keep `SCAN_DISTANCE`. The wizard shows an "8-bit TIFFs" row under
  "Film scans" and a note after the distance choice when the rule applies.
- **The wizard shows the typical file size next to every distance**, at
  45 / 24 / 12 MP ("JXL size from a 16-bit TIFF (typical)" over the
  columns), with an 8-bit TIFF's lossless size in the note. "Your distance"
  first shows every distance from 0 to 25 plus the TIFF sizes (16/8-bit,
  uncompressed/ZIP). Medians of the 40 photos above, cjxl 0.12.0 effort 7;
  `docs/file_sizes.md` has the full table with ranges.
- **The distance lists**: `d=0.7` "visually lossless (keeps the grain
  texture)" in both; `d=1` "visually lossless (JPEG XL's definition)"; the
  smaller copies name `d=2`/`3`/`5` by cjxl's `-q` scale (about quality
  79/68/46) — `d=5` is new. Nothing above 5: from `d=10` libjxl halves the
  resolution by itself (a sweep of 8 photos, `d=1` to `25`: the score at
  100% drops from 48 to 17 between `d=7` and `d=10` for ~30% less size); a
  resize makes a better small copy. Shorter names, the dashes after the
  distances line up.
- The wizard's notes and hints use a lighter grey (Rich's `dim` was hard to
  read on Windows Terminal).

## v2.23.0

**Released 2026-11-05.** Supersedes v2.22.5. Nothing to do when upgrading;
one wizard detail moved (the review's rows are numbered in a new order).

- **Faster derivatives and JXL -> TIFF.** The 16-bit PNG ImageMagick hands to
  the next step is a temp file; it is now written without zlib, which cost
  ~6.5 s of one CPU thread per 45 MP photo. An sRGB derivative of seven Z8
  masters on an SSD: 124 s -> 74.6 s with one worker, 26.7 s -> 17.9 s with
  eight; the JXLs have the same pixels. Measured on the owner's library of
  2026-11-04: the SRGB preset (5944 masters) took about 4 h, of which ~35 min
  planning on a hard disk.
- **`--export-jpeg-folder`** (transcoder): the folder a JXL -> JPEG/PNG run
  of modes 6/7 writes under the export marker. It was always
  `EXPORT_JPEG_FOLDER` (`JPEG_recovered`, the bit-exact recovery's folder),
  with no flag. The wizard's "Output folder name under the marker" and the
  manifest's `ExportJxlFolder` column now reach it on `jxl2jpeg`/`jxl2png`
  rows (they were refused there).
- **The wizard in tables.** Every choice list (task, quality, settings…) and
  the mode list are framed tables in Rich; the review is one table (#,
  Option, Value, From) with the actions grouped by intent ("Change [1-10]
  edit an option listed above", "Run [r] RUN [d] dry run first"…) and
  "type a key, [r] to run (Enter shows this screen again)". The rows are
  ordered by what is chosen first (distance, film scans, effort, existing
  outputs), then where it runs, then the technical switches. One blank line
  before every question; a long default (a path) on its own line; no empty
  "()". No "Step 4/5" titles any more; the scripts' folder names are named
  under Settings, menu 9 -> 2.
- **Start-up.** The once-a-day release check runs in the background: the
  menu waits half a second at most, and a late answer shows at the next
  menu. The jxl-thumb tip also shows when Microsoft's JPEG XL extension
  makes the thumbnails (slow, washed-out ProPhoto/Adobe RGB), with a `[T]`
  key that opens jxl-thumb's page. Settings (menu 9 -> 1) can turn both
  reminders off.
- **One name per mode on every screen** (mode 6 was "Marker _EXPORT
  (full)", "Marker export (full)", "Export (full)" and "below the export
  marker" depending on where you looked), arrows written as →, "job"
  instead of "workflow", lower-case keys, yes/no instead of True/False.
  The main menu says which job "Repeat last job" repeats; the presets, the
  last job, the folder list, the [D] layouts, Auto Mode's analysis and
  preview, the wizard defaults, the scripts' settings and the options
  screen are tables; the review explains its From column, and the command
  line or a refused expert flag stays on screen under it. A dry run ends
  with "Dry run finished — nothing was written".
- Fixes: the review's "Existing outputs" showed no origin (#608); menus
  5/6/7 offered the whole user profile as their folder (#609); the detailed
  view's mode 4 example renamed a folder to itself (#610); Auto Mode's
  folder preview existed only in Rich (#611); a deleting JPEG -> JXL run
  under load could keep JPEGs whose JXL was fine, because a checksum lock an
  antivirus held was never removed (#612: the delete is retried, the wait is
  30 s).

## v2.22.5

**Released 2026-11-04.** Superseded by v2.23.0. Supersedes v2.22.4. Distances from 15 to 25 are
accepted everywhere: `--distance` of the encoder, the transcoder and the
recompressor, `--scan-distance`, the wizard's questions and the settings
file. 25 is cjxl's own limit ("Allowed range: 0.0 ... 25.0", checked on
libjxl 0.11.1, 0.11.2 and 0.12.0: d=25 encodes, d=26 is refused); the
toolkit's 15 came from an early validation (v1.x) and was never cjxl's. A
stored distance above 25 is clamped to 25 (it was clamped to 15).

## v2.22.4

**Released 2026-11-04.** Superseded by v2.22.5. Supersedes v2.22.3. Nothing to do when upgrading:
Enter still takes the recompressor's own distance (`CJXL_DISTANCE`, 1.0).

- **"Make smaller or resized JXL copies" offers named distances** in cjxl's
  recommended range (0.5 .. 3.0, `cjxl --help`): d=0.5 high-quality lossy,
  d=1 visually lossless for viewing, d=2 smaller (phones and sharing), d=3
  smallest recommended, and your own distance. It used to ask a number.
- "your distance" says the range the toolkit accepts: 0-15 (25 since
  v2.22.5).
- "Archive TIFFs" (v2.22.3) keeps its list; its last entry also says 0-15.

## v2.22.3

**Released 2026-11-04.** Superseded by v2.22.4. Supersedes v2.22.2. Two texts of the quality step:
the 8-bit/16-bit tip is printed under the list of distances (it came before
it), and the line about film scans names the review's new Film scans row
(it still said "the review's options"). Nothing else changed.

## v2.22.2

**Released 2026-11-04.** Superseded by v2.22.3. Supersedes v2.22.1. Nothing to do when upgrading:
Enter on the quality question still takes your default distance (0.1 unless
changed in Settings), and the command lines are the same.

- **"Archive TIFFs" offers six distances, each named:** d=0 lossless (exact
  replica), d=0.05 finest lossy (cjxl 0.12 rounds every lower lossy distance
  to the same file), d=0.1 near-lossless (recommended), d=0.5 high-quality
  lossy (some headroom for later edits), d=1 visually lossless for viewing
  (JPEG XL's definition: for final copies, not further editing), and your
  own distance. The keys moved: 0.1 is now `3` (it was `2`, which showed
  your default distance), 1.0 is `5`, custom is `6`.
- A tip with the list: 8-bit TIFFs gain little from d=0.05/0.1 over
  lossless (8-bit gray comes out larger), 16-bit TIFFs get much smaller
  lossy — measured in [file_sizes.md](../file_sizes.md).
- **The review names the distance** (`0.1 — near-lossless`) and adds a
  **Film scans** row right below it: the distance film scans get
  (`SCAN_DISTANCE`, lossless by default), editable there (`--scan-distance`).
  It used to be one line in the quality step and an entry of `[a]`.
- The distance prompts use the same names.

## v2.22.1

**Released 2026-11-04.** Superseded by v2.22.2. Supersedes v2.22.0. Nothing to do when upgrading:
the same questions in the same order with the same wording, and the same
command lines.

- **Every wizard question goes through the question layer** that v2.22.0
  introduced for the New job and its review screen. The rest (the mode step
  with `[A]`/`[M]`/`[D]` and the delete questions, Step 5's marker/subfolder/
  output questions, the detailed mode view, the auto-mode menus, the manifest
  pick/confirm/"run anyway" questions, Settings, the presets menu and the
  questions of a repeated job or preset, the Explorer-thumbnail and jbrd
  flows, the main menu, reset/move settings) asked through `input()` and
  Rich with one copy of each question per renderer. Each now asks once, with
  its Rich and plain wording kept, so tests can answer it by id. A new test
  fails on any `input()` or Rich prompt outside that layer.
- Two small differences: in Settings with Rich, a workers/quality/effort
  answer that is not a number keeps the current value (Rich used to ask
  again, the plain screen already kept it); "Erase all settings?" and
  "A settings file already exists ... Overwrite?" take `yes` as well as `y`.

New tests fail on v2.22.0 (9 of 10; the tenth checks the Rich main menu,
unchanged). 3393 tests; the real-photo battery passes (132 checks, all optional fixture folders, run inside a hostile folder).

## v2.22.0

**Released 2026-11-04.** Superseded by v2.22.1. Supersedes v2.22.0_beta1 and v2.21.0. Everything in
[v2.22.0_beta1](#v2220_beta1) (every script option from the wizard, menus for
renamed folders, the ICC cache and the scripts' own settings, round 71), plus
the third part of the wrapper redesign. Three command lines behave
differently and the menu numbers changed — see
[Upgrading](../upgrading.md#v2220-a-jxl--jpeg-never-deletes-the-jxl-modes-67-anchor-below-the-input-and-leave-derivatives-out).

- **The wizard by task.** The main menu is grouped (convert, maintain,
  settings): 1 New job, 2 Repeat last job, 3 Presets, 4 Folder list
  (manifest), 5 renamed folders, 6 Explorer thumbnails, 7 JPEG archives
  (jbrd), 8 ICC test cache, 9 Settings (wrapper defaults, script settings,
  reset, move), D dependencies; the beta's letters R/C/S still work. A New
  job asks what to do (archive TIFFs, restore TIFFs, smaller or resized JXL
  copies, export JPEGs or PNGs, archive JPEGs bit-exact, get the original
  JPEGs back, re-encode JPEGs lossy), the folder, the mode (with `[A]`, `[M]`
  and `[D]` as before) and the quality, then shows one review screen instead
  of Steps 6-7: every essential option with where its value came from (you,
  the last job, the settings, the script), `[a]` all options, `[/]` search,
  `[c]` the command line, `[x]` expert flags, `[d]` a dry run and back, `[r]`
  run, `[s]` save as a preset, `[b]` back. Started with `[r]` right away, a
  job runs what the old wizard ran with Enter everywhere: a test compares the
  command lines of every task in modes 1 and 6 with the old wizard's.
- **Presets v2.** A preset is saved as the job plus the old fields, because
  the settings file is shared with older copies of the toolkit; existing
  presets and the last job are read as before. The owner's six presets
  replay the same command lines.
- **One table of pre-run checks** for the direct run, the manifest rows and
  unattended presets (`_GATE_RULES`), with the same messages in the same
  order.
- **A notice when a newer release is out**: the menu asks GitHub at most once
  a day (3-second limit, silent without a network) and adds a line plus a `U`
  entry that opens the release page; betas are ignored, the Windows program
  follows its own releases, `--run-preset` never asks. Off with
  `check_for_updates` or `JXLPHOTO_NO_UPDATE_CHECK=1`.
- The suite runs with `-n 16` (3.5 min instead of 7.8 at `-n 8`) and the
  real-photo battery runs its independent sections side by side (`--jobs`,
  default 4); its report keeps the same checks in the same order.

New tests for each change fail on v2.22.0_beta1, the old wizard's command
lines and the owner's presets included. 3382 tests; the real-photo battery
passes (132 checks, all optional fixture folders).

## v2.22.0_beta1

**Pre-release, 2026-11-04.** Superseded by v2.22.0. Last stable then: [v2.21.0](#v2210). The second part
of the wrapper redesign (every option reachable from the wizard, the scripts'
settings without editing them) and the rest of the 2026-11-03 audit. Three
command lines behave differently — see
[Upgrading](../upgrading.md#v2220-a-jxl--jpeg-never-deletes-the-jxl-modes-67-anchor-below-the-input-and-leave-derivatives-out).

- **Every script option from the wizard.** The Step 7 summary has an `O` key:
  all the options of the job's direction, grouped, with their values; `/text`
  filters ("buf" finds `--buffering`). The fifteen flags the wizard never
  passed (`--buffering`, `--no-preflight`, `--clean-staging`,
  `--icc-png-strategy`, `--scan-scope`, `--restamp-then-sync`,
  `--explorer-thumbnail`, `--allow-incomplete-groups`, `--compress-metadata`,
  `--output-name`, the sharpening parameters, …) are set there, saved with the
  last session and the presets, and checked against each other before the run
  (`--restamp-then-sync` with a delete is refused before the HHMM time). The
  summary lists them on an `Options:` line.
- **New menus.** `R` fixes the path records after a folder was renamed or
  moved (`--restamp-moved`, dry run first); `C` resets the encoder's ICC test
  cache; `S` edits the four scripts' settings — folder names, timeouts, the
  memory cap, thumbnail sizes, the recompressor's policies — in a JSON overlay
  instead of the `.py` files. Each script reads and checks it when it starts
  and logs the file and every value it took; deletion, confirmations, guards,
  verification thresholds, `OVERWRITE`, `STRIP_METADATA` and the encoder's
  copy of the original profile are never taken from it. Menu letters work in
  either case.
- **A JXL → JPEG or 8-bit PNG never deletes the JXL (#600).** The owner's
  decision on T-B of the audit: like the decoder's 8-bit TIFF and the
  recompressor's derivatives, a lossy or lower-depth copy is not a
  replacement for the master. The bit-exact JPEG recovery and a 16-bit PNG
  still delete.
- **Modes 6/7:** the anchor is the first `_EXPORT` at or below the input, no
  longer a folder above it that happens to match (`Lightroom_Export`, #601);
  derivatives next to their master are left out instead of stopping the run
  on a duplicate output (#602).
- **Expert flags:** a `--mode` there is refused (it ran behind checks made for
  another mode, #603); the flags are parsed with the script's own command line
  before the run, so a typo no longer fails after the HHMM time (#604;
  `build_parser()` in the encoder, decoder and recompressor, `--help`
  unchanged).
- Found by the review on Windows: menu C showed a Python traceback for a user
  name outside the ANSI code page (#605); on the options screen typing 1 for
  `--buffering 1` set level 0 (#606, never released); the overlay could turn
  off the original-profile copy (#607, never released).

The argv of the owner's six presets is identical to v2.21.0's. New tests for
each fix fail on the commit before it, real-codec and real-exiftool ones
included, in folders with Japanese characters, `[ ]`, a space and `%`. 3300
tests; the real-photo battery passes (132 checks, all optional fixture
folders), with no overlay and with one that changes the encoder's
`EXPLORER_THUMBNAIL_SIZE` to 512.

## v2.21.0

**Released 2026-11-04.** Supersedes v2.20.0. The rest of the 2026-11-03 audit.
Most fixes close rare combinations; three of them are things you may notice —
see [Upgrading](../upgrading.md#v2210-lossy-jxl--jpegpng-keeps-the-masters-profile-metadata-failures-keep-the-source).

- **JPEG/PNG from some lossy masters carry their real colour profile (#568).**
  A master whose encode kept its profile only in XMP — the cautious ICC
  strategy does this for scanner and table-curve profiles (ROMM with a linear
  toe, eciRGB v2) — came out of a JXL → JPEG/PNG conversion without
  `--icc-profile` labelled sRGB, its numbers still in the other space. The
  output now gets the master's own profile, with djxl's pixels and JPEG bytes
  unchanged. A lossy master that stores its profile as an ICC blob is
  converted back to it through ImageMagick, which that path now needs. If you
  delivered JPEGs from such masters, convert them again.
- **Less memory per worker (#569, #570).** The encoder builds the PNG it hands
  to cjxl in blocks (the same bytes) and no longer copies a 16-bit page; its
  worker cap now also counts that memory, so a machine with little free memory
  may run fewer workers. The decoder's 256 px preview no longer converts the
  whole image to floating point (the same preview).
- **A failed metadata copy keeps the source (#571).** In the transcoder's lossy
  conversions, a metadata copy or marker write that exiftool fails is an error
  for that file: the output is removed and `--delete-source` keeps the source,
  as the encoder and the decoder already did.
- Smaller fixes, each for an unusual setup:
  - in place with a staging folder, the copy out of staging is checked before
    it replaces the source (#572);
  - the cautious ICC test runs at a film scan's own distance
    (`--scan-distance`), not the run's (#573);
  - the recompressor keeps a page of a split whose other pages are not in the
    run (#574);
  - a path given relative to a deep working folder reaches cjxl/djxl past 260
    characters (#575);
  - a split moved to another folder or drive that lost a page heals into one
    group when the page set is the same (#576);
  - an output folder that is the input under another name (a junction, a subst
    drive, a UNC share) is treated as in place (#577);
  - `--clean-staging` sweeps nothing while another run uses the same staging
    folder (#578);
  - a checksum line whose lock timed out is retried at the end of the run
    (#579); `--repair-jbrd` keeps the archive's date (#580); with
    `DELETE_SOURCE_REQUIRE_MD5 = False`, a JXL next to a JPEG it does not
    rebuild is kept (#581);
  - the decoder fails a file whose dc:Relation could not be read or cleared
    (#582); the box reorder holds a file once (#583); the TIFF check before a
    delete accepts BigTIFF (#585); the pixel check of a lossy ICC-blob master
    names the real reason it cannot compare (#584).

Measured 2026-11-03 on 44.3 MP 16-bit exports (python.exe private bytes, same
run times): the encoder's Python side per worker went from +1.12 to +0.74 GB at
d=0 and from +0.96 to +0.44 GB at d=0.1 (the cap adds 19 bytes per pixel); the
decoder with its preview, 4 workers on 45 MP masters, from 9.73 to 4.28 GB, and
one 84 MP master from 5.47 to 2.41 GB. New tests for each fix fail on v2.20.0,
real-codec and real-exiftool ones included, in folders with Japanese
characters, `[ ]`, a space and `%`. 3147 tests; the real-photo battery
passes (132 checks, all optional fixture folders).

## v2.20.0

**Released 2026-11-03.** Superseded by v2.21.0. Supersedes v2.19.2. Hardening from a full read of
the five scripts; most fixes close rare combinations. Two command lines
behave differently — see
[Upgrading](../upgrading.md#v2200-unreadable-provenance-records-are-refused-modes-67-skip-other-scripts-folders).

- **An output whose provenance record could not be read is refused (#563).**
  When the planning-time exiftool read failed or stalled (a very busy disk,
  a file locked by another program), every script took that output for an
  old archive without a record and overwrote it — and it may have been
  another photo's only copy. It is refused now, with "its provenance markers
  could not be read" (a warning with `--no-overwrite-guard`); the next run,
  once exiftool reads the folder, goes ahead. The delete gates already kept
  such sources.
- **Modes 6/7 skip the other scripts' folders (#565).** Below `_EXPORT` the
  decoder and the recompressor took the recompressor's derivatives
  (`16B_JXL_small`, …) and the transcoder's JPEG archives (`JXL_jpeg`) for
  masters; with the same file names as the masters, the run stopped on the
  duplicate output, every time. Those folders are skipped (names read from
  the other scripts' settings); a folder the encoder writes masters into is
  never skipped, nor the subfolder mode 7 asks for. The wrapper's manifest
  check follows. A folder named only on a command line (another run's
  `--export-jxl-folder`) is not known yet: use mode 7 there.
- **The planning phase reports progress (#566).** The exiftool reads before
  the first file printed nothing until they finished, and on a large library
  on a busy disk that could pass the wrapper's 60 minutes without output,
  which stopped the run as hung. Each read now prints `N/M read` between
  batches once it is slow, and the wrapper's limit is a setting
  (`child_idle_timeout_minutes` in its config file).
- **A restamp keeps the Explorer thumbnail before the image data (#564).**
  `--restamp-moved`, `--restamp-then-sync` and the `--provenance adopt` stamp
  moved a master's thumbnail box to the end of the file. jxl-thumb reads
  every box, so Explorer kept showing it; menu option 9
  (`--refresh-explorer-thumbnails`) now also moves such a box back, bytes
  unchanged (`REORDERED`).
- **One option registry in the wrapper.** The direct run and every manifest
  entry build the script's command line through the same code, from one
  list of options; the 25 recorded command lines and the owner's presets
  come out identical. A direct JXL → JPEG/PNG run now says when it ignores a
  rename left in its options (#567).

New tests for each fix fail on v2.19.2 (real-exiftool and real-codec ones
included, Japanese + `[ ]` + space + `%` paths). 3044 tests; the real-photo
battery passes (132 checks, all optional fixture folders).

## v2.19.2

**Released 2026-11-03.** Supersedes v2.19.1. IrfanView shows the EXIF of
JPEG → JXL files; older ones can be repaired in place. See
[Upgrading](../upgrading.md#v2192-irfanview-shows-the-exif-of-jpeg--jxl-files-repair-older-ones-in-place).

**IrfanView never showed the EXIF of a JPEG → JXL file (#562).** cjxl
Brotli-compresses the Exif and XMP boxes it copies from a JPEG (`brob`
boxes) unless told otherwise, and IrfanView reads the EXIF only from a
PLAIN `Exif` box placed before the XMP and before the image data. Three
copies of one transcoded JPEG, checked by the owner: the transcoder's
(compressed) showed only the file name; cjxl's own with plain boxes but the
Exif after the first codestream box showed nothing; the transcoder's with
its boxes decompressed in place showed everything. Documented as a viewer
limitation until now.

- The transcoder passes `--compress_boxes=0` to cjxl on both encode paths
  (lossless JPEG → JXL and the convert path). The JPEG rebuilt with
  `djxl --reconstruct_jpeg` is byte-identical either way.
- New setting `COMPRESS_METADATA_BOXES` (default `False`; flag
  `--compress-metadata`) keeps cjxl's compression for the smallest file.
  Measured over 23 varied JPEGs (libjxl 0.12.0, effort 7): plain boxes cost
  a median 2.3 KB per photo, 30 KB at most, 0.19 % of the total; 0.03 %–0.6 %
  on camera JPEGs of several MB — the JPEG itself spent that room on them.
- `--repair-jbrd` (menu option 8) also fixes existing `jbrd` archives whose
  layout IrfanView cannot read (compressed EXIF/XMP, or an Exif box after
  the XMP or the image data). The plain boxes come from cjxl run on the
  rebuilt JPEG and replace the compressed ones one for one; the codestream
  and the `jbrd` box must come out byte-identical and the copy must rebuild
  the very same JPEG (MD5) before it replaces the file, which keeps its
  modified date; `checksums.md5` gets the JXL's new self-hash. A file that
  cannot be proven is left as it was (`EXIF LAYOUT LEFT AS IS`, a warning).
  With `COMPRESS_METADATA_BOXES` the layout is left alone. The audit now
  checks files in parallel (`--workers`, up to 8) and shows N/total with the
  time left. The layout step uses cjxl; without it the run still repairs
  the reconstruction and says, once, that the layout was not checked.

12 new real-codec tests (`tests/test_jpeg_exif_plain_boxes.py`, Japanese +
`[ ]` + space + `%` paths); the 11 that exist at v2.19.1 fail there.
2889 tests; the real-photo battery passes (132
checks; new: every transcoded JPEG has a plain Exif where IrfanView reads
it, and `--repair-jbrd` fixes old-style archives of all 23 varied JPEGs that
still rebuild bit for bit).

## v2.19.1

**Released 2026-11-02.** Superseded by v2.19.2. Supersedes v2.19.0. IrfanView shows the EXIF of
new JXLs again; files written by v2.17.0 to v2.19.0 can be repaired in place.
See [Upgrading](../upgrading.md#v2191-irfanview-shows-the-exif-again-repair-older-files-in-place).

**IrfanView showed no EXIF in JXLs written since v2.17.0 (#561).** IrfanView
reads the EXIF only when the `Exif` box comes before the `xml ` (XMP) box.
`reorder_jxl_boxes` moves the metadata boxes ahead of the codestream
(IrfanView stops reading there) but kept their relative order, and since
v2.17.0_beta1 the encoder writes the source's XMP as one block, in its own
exiftool call, before the EXIF (`_preload_xmp_block`, which keeps a
scanner's XMP whole). Every master came out XMP → Exif, and so did the
recompressor's derivatives made from them. Found by the owner while
re-encoding with v2.19.0; three copies of one master settled it (only the
one with its Exif box moved first showed the EXIF), and the encoders of
v2.14.0–v2.16.2 write Exif → XMP. The EXIF was always in the files: exiftool
reads it and the decoder carries it to the TIFF.

- The reorder sorts the Exif box (or a `brob` holding one) first in the
  encoder, the recompressor and the transcoder (`_exif_box_rank`,
  parity-pinned; a stable sort, so every other box keeps its order).
- `--refresh-explorer-thumbnails` (menu option 9) also repairs existing
  files: it moves the Exif box before the XMP box in place
  (`_exif_after_xml`, `_move_exif_first`), logged `REORDERED`, through the
  same temp copy, whole-codestream SHA-256 comparison, integrity check, kept
  modified date and atomic swap as the thumbnail rewrite, and also where it
  writes no thumbnail (a lossy file without jxl-thumb, `off`).

**`WORKER_MEMORY_FRACTION` in the TIFF encoder is 1.0** (was 0.8), the same
as the recompressor since v2.9.0: the per-worker estimate already sits above
the measured peak. Set 0.8 back for a machine that runs other heavy programs
during a conversion.

10 new real-codec tests (`tests/test_exif_box_order.py`, Japanese + `[ ]` +
space + `%` paths); 8 fail on v2.19.0, the plain recompression and the
transcoder were right already and stay as guards. 2877 tests; the real-photo
battery passes (129 checks; a new one: every master has its Exif box before
the XMP).

## v2.19.0

**Released 2026-11-02, superseded by v2.19.1.** Supersedes v2.18.1. The copy of the original ICC
profile moves to where the toolkit keeps its other markers. Nothing to do
for files you already have; read the note on older versions in
[Upgrading](../upgrading.md#v2190-the-icc-copy-moves-to-a-jxlphoto-iccprofile-marker)
if another computer still runs an older one.

**Why.** Since v1.x the encoder appended the original profile, base64, to the
XMP `CreatorTool` field: `Capture One Windows | ICC:AAAD…`. Any program
that shows the "creator software" field showed that block of thousands of
characters there, and CreatorTool is meant to say which program made the
photo, not to hold data.

**What changed.** The copy is now one entry of `XMP-dc:Relation`, next to
`jxlphoto-src`, `jxlphoto-depth` and the rest:
`jxlphoto-iccprofile:<base64>` (not `jxlphoto-icc:`, which is the page flag
`jxlphoto-icc:inherited`). CreatorTool keeps only the program's name.

- **Encoder**: writes the token. A TIFF that still carries an old
  `ICC:` block (decoded with `--no-icc-cleanup` by an older version) gets it
  stripped from CreatorTool, so the new master has one copy.
- **Decoder, transcoder, recompressor** read the token first and the old
  CreatorTool block second (`_carried_icc`, parity-pinned in the three), with
  the same validation as before (strict base64, at least 128 bytes, `acsp` at
  offset 36). The decoder drops the token from the TIFF (`CLEANUP_XMP_ICC_MARKER`,
  kept with `--no-icc-cleanup`). The transcoder drops both forms from every
  JPEG/PNG.
- **Recompressor**: an output written from a v2.18.x file moves the old block
  to the token (`_legacy_icc_lines`); `--output-icc` replaces the token with
  the target profile, resize/sharpening keep the source's. In a plain
  recompression the move costs one exiftool read per file; when that read
  fails, the output keeps the old form (still readable) instead of failing.
- **No migration.** Files already on disk are never rewritten for this.
  Re-encoding the TIFFs with `--overwrite`, or recompressing, writes the new
  form.

**Why not a custom XMP namespace** (`XMP-jxlphoto:SourceICC`): exiftool reads
an unknown namespace without a config file, but `-tagsfromfile … -xmp:all`
without `-config` silently drops it. The scripts make 29 such copies; one
missed `-config` would lose the only exact profile of a lossy master.
`dc:Relation` is already carried by every one of them.

**Older versions cannot read the token.** It matters for a lossy master
whose profile was kept out of the codestream (`ICC_PNG_STRATEGY`: some
scanner profiles under the default `cautious`, every profile under `skip`),
where the XMP copy is the only real profile. Measured: such a v2.19.0 master
decoded by the v2.18.1 decoder gives the right pixel numbers but no ICC tag
at all, so the TIFF looks like sRGB. A master whose profile is in the
codestream (most camera exports) keeps its colours, but the older decoder
writes the equivalent profile djxl reports (`RGB_0.3457;0.3585_…`) instead
of the original bytes and name (measured on a lossy ProPhoto master).

Not changed: the transcoder's plain JXL → JPEG/PNG decode (no
`--icc-profile`, resize or sharpening) still keeps the profile djxl reports
and never reads the XMP copy, in either form.

19 new real-codec tests (`tests/test_icc_in_relation.py`, Japanese + `[ ]` +
space + `%` paths; 16 of them fail on v2.18.1, the other 3 guard the old form).
2866 tests; the real-photo battery passes (128 checks; two new ones check that
every master carries its profile as one token, byte for byte the TIFF's, and
that no copy is left in CreatorTool or in a decoded TIFF).

## v2.18.1

**Released 2026-11-01, superseded by v2.19.0.** Supersedes v2.18.0. A faster sync in the
recompressor; nothing to do when upgrading.

**A sync plans only what it will process.** Before the first file is
converted, the recompressor used to read every source's encode record with
exiftool and walk its boxes for a `jbrd`. On a hard disk that is roughly
0.15–0.25 s per file, minutes on a big folder. And on a scheduled sync most of
those files are then skipped because their output is already up to date. That
skip never depended on what planning read: `convert_one` checks "the output
exists and is newer than the source" before it looks at anything else. So the
planning time of those files was thrown away.

Up-to-date files are now set aside first, from the two files' dates alone
(`_mark_up_to_date_items`), and never read. The log says how many:

```text
1290 file(s) already up to date at the destination: skipped without reading them
Planning 65 file(s): reading each one's encode record and checking for a jbrd box — ...
```

and the `Planned in` line gains the time of that check. What stays as it was:

- **Derivative runs** (`--output-icc`, resize, sharpen: the sRGB and mobile
  copies) still read each existing derivative's `jxlphoto-derived` label, to
  see whether the recipe or the distance/effort changed. Only their own
  derivatives with nothing to re-derive are set aside; a file at the
  destination that is not one keeps its refusal. Their planning roughly halves
  (one exiftool read per file instead of two).
- **Runs that delete** (`--delete-source`), `--overwrite` and **in-place runs**
  (mode 8, mode 0 without an output folder) plan every file, as before: the
  delete gates and the multi-page veto see fully planned items.

Side effects: an up-to-date file no longer reaches the batch prompt of
`--on-downgrade ask` (and the other `ask` policies). A file whose source
changes while the run is going waits for the next run instead of being
converted unplanned. Two sources sharing one destination still abort the run
even when that output is up to date.

The encoder's sync (TIFF → JXL) is unchanged. It reads each TIFF's page
layout because the output names depend on it, and `--restamp-then-sync` has
to read every master's record.

2844 tests; the real-photo battery passes (126 checks; a new one runs the
SRGB and MOBILE presets again and checks that they plan nothing).

## v2.18.0

**Released 2026-10-29, superseded by v2.18.1.** Supersedes v2.17.0 and the v2.18.0_beta1
pre-release, and ships all of it (below) with no change since: runs that delete
TIFFs check every JXL's pixels first, plus the round-66 hardening (#551–#560).
See [Upgrading](../upgrading.md#v2180-deleting-tiffs-checks-pixels-old-thumbnail-pages-are-removed-derivatives-skip-them).
2835 tests; the real-photo battery passes (125 checks).

## v2.18.0_beta1

**Released 2026-10-29 as a pre-release, superseded by v2.18.0** (which ships
all of it). One safer default and the
fixes from an audit of what changed since v2.15.2 (round 66, #551–#560); none
of those looked for had a case on the owner's archive. See
[Upgrading](../upgrading.md#v2180-deleting-tiffs-checks-pixels-old-thumbnail-pages-are-removed-derivatives-skip-them).

- **A TIFF re-encoded with fewer pages no longer leaves its old pages behind
  (#551).** The group id of a split hashes its page set, and nothing removed
  the pages of the previous layout: `--thumbnail-mode exclude` with
  `--overwrite` after an `auto` archive, a photo re-exported from Capture One
  (whose thumbnail `auto` drops) after a first export from another program, or
  a scan saved again without its IR page left `photo_page1_thumbnail.jxl` or
  `photo_page1.jxl` under the old id; the decoder warned "Multi-page group is
  INCOMPLETE" and wrote an extra TIFF, and derivative runs copied it. After a
  run, for every TIFF it rewrote completely and that still exists, a leftover
  thumbnail page is removed (its name pattern, this TIFF's `jxlphoto-src`, a
  group id the new pages do not carry); a leftover real page is never deleted,
  only reported with a warning. The summary counts both.
- **A derivative run skips thumbnail pages (#552, #555).** `--output-icc`,
  `--resize-*` and `--sharpen` (colour-converted, resized or sharpened copies
  of the masters) wrote a 160×120 copy of the small preview page some TIFFs
  carry, for every TIFF whose thumbnail page `auto`
  keeps since v2.17.0. Logged once, apart from the "got no derivative"
  warning; a plain recompression keeps the pages, so a split stays complete.
  The transcoder's resized, sharpened or colour-converted JXL → JPEG/PNG did
  the same and skips them too (`--force-convert` and auto mode); a plain
  decode still converts every file.
- **exiftool works with a temp folder outside the Windows code page (#553).**
  The argfile's path goes on exiftool's command line, which it reads in the
  ANSI code page: with `%TEMP%` in characters that code page does not hold (a
  Windows user name in another script), every exiftool call of all four
  backends failed, "Error opening arg file". Such an argfile now goes to
  exiftool on stdin; every other call is unchanged.
- **A film scan's refusal names `--scan-distance` (#554).** A scan archived at
  the run's distance before v2.17.0 is refused by `--delete-skipped` and the
  adopt scan (it is verified at `SCAN_DISTANCE`); the message now says so and
  names `--scan-distance same`.
- **A JPEG → JXL run stopped midway no longer leaves JPEGs that are never
  deleted (#556).** With staging, the archives' checksum lines reached their
  folders only once the whole run was over; a run stopped before that
  (killed, Ctrl+C, a power cut) left the JXLs already moved without them, and
  every later deleting run kept their JPEGs ("no checksum to prove it").
  Nothing was deleted wrongly. The lines are now filed as each JXL lands
  (without staging, right after its atomic swap, never before it), and a JXL
  found without one is accepted once `djxl --reconstruct_jpeg` gives the JPEG
  back byte for byte. Found by stopping a deleting JPEG → JXL run midway on
  copies of real JPEGs.
- **A lossless JPEG archive is never overwritten by another photo of the same
  name (#557, #558).** Without its `checksums.md5` line (deleted, left behind
  when only the `.jxl` files were copied, or written with `--no-md5`), the
  transcoder's lossless archive was overwritten by any same-named JPEG a later
  `--sync` or `--overwrite` met, and the lossless JXL → JPEG recovery could
  overwrite a JPEG its JXL does not hold. The recompressor's verbatim copy of
  such an archive — the only copy once `--delete-source` removed its source —
  was overwritten by another same-named file in a flat output folder: a jbrd
  file carries no provenance marker to compare. Both now ask
  `djxl --reconstruct_jpeg` and refuse unless it is the same JPEG, with
  `--no-overwrite-guard` too.
- **In-place edits never put back an older version (#559).** The restamp of
  a renamed folder (`--restamp-moved`, `--restamp-then-sync`, the adopt
  stamp), `--refresh-explorer-thumbnails` and `--repair-jbrd` work on a copy
  for a second or two and then swap it in; a file another run rewrote in that
  window went back to its old version. The swap now happens only if the file
  did not change meanwhile — otherwise it is left as it is and reported.
- **A run that deletes TIFFs verifies every JXL first.** `VERIFY_ROUNDTRIP`
  in the encoder is now on by default (it was opt-in): the JXL is decoded and
  compared with its TIFF before the TIFF goes — the only delete check that
  looks at pixels, and the one that catches a black or scrambled encode that
  passes every structural check. Deleting runs take about twice as long;
  other runs are unchanged. `VERIFY_ROUNDTRIP = False` restores the old gate;
  the menu says it is on instead of asking. See
  [Upgrading](../upgrading.md#v2180-deleting-tiffs-checks-pixels-old-thumbnail-pages-are-removed-derivatives-skip-them).
- **The decoder never writes over a TIFF edited during the decode (#560).**
  It checks that an existing TIFF is its own unedited decode when a decode
  starts and swaps the new one in when it ends (with staging, when the whole
  folder is done); an edit saved in between was replaced. Now the TIFF must
  be unchanged at the swap, or the new decode is discarded, the TIFF kept and
  the photo reported as refused.

Tests: `tests/test_audit_261029.py` (the 15 of #551–#555 all fail against
`989b670`; against `025b1dc`, 6 of the 7 of #556, 3 of the 4 of #557 and of
#558, the 4 of #559 and the 2 of #560 fail — the others guard the legitimate
case) and one in `tests/test_delete_skipped_children.py`.

## v2.17.0

**Released 2026-10-24.** Supersedes v2.16.2 and the v2.17.0_beta1
pre-release, and ships all of it (below). Film scans are archived lossless and
come back the way their scanner software expects them. Two defaults change:
see [Upgrading](../upgrading.md#v2170-thumbnail-pages-are-kept-by-default-film-scans-are-lossless).

- **Film scans are archived lossless by default.** A film scan (its Software
  tag names a program in `SCANNER_SOFTWARE`, it has an IR channel, or it has
  neither a Software tag nor camera EXIF, like lab and Epson Scan output) gets its
  own distance, `SCAN_DISTANCE = 0`, in the same run as every other TIFF;
  `--scan-distance` sets it per run (`same` = the run's `--distance`), and
  `--scan-scope raw` keeps only raw scans lossless (the scanner's own ICC
  profile, no profile at 16 bits, or IR), letting final ones follow
  `--distance`. Why: the owner's raw negative recompressed to `d=0.3` showed
  clearly visible loss after his usual processing (inversion and curves
  magnify it), a scan can only be redone by scanning again, and many final
  scans are the only copy left. The encode, its record, `--verify-roundtrip`,
  the delete gate and the adopt scan all use each file's own distance; the
  memory cap budgets for the hungrier one and the space preflight counts the
  scans at full size. Every page of a scan carries `jxlphoto-scan:raw|final`.
- **The recompressor never re-encodes a film scan lossy unless asked**
  (`--on-scan`, default `copy` = verbatim). It reads the marker, or for
  masters archived earlier the IR page marker, the Software tag, or a TIFF
  origin with neither a Software tag nor camera EXIF; a lossless
  request and derivatives are never affected. `--scan-scope raw` protects raw
  scans only.
- **A guessed scan is announced.** A TIFF with neither a Software tag nor
  camera EXIF is only probably a scan, so the run counts the scans it encodes
  at the scan distance by reason (scanner software, IR page, guessed) before
  the first encode — only the TIFFs it will write — and again in the summary
  and the wizard's recap, listing the guessed ones' folders with how to opt
  out. A TIFF without either tag that carries a 160×120 page, the thumbnail
  cameras write, is a camera TIFF: the owner's library had 455 (Fuji S5 Pro,
  Nikon E990) rewritten without any tag, and none of its ~2 300 scans had
  such a page. It is marked `jxlphoto-scan:no`, which the recompressor reads.
  The wizard mentions the scan distance where the distance is chosen, and the
  summary counts the thumbnail pages a run kept.
- **A '%' in a file name no longer loses the metadata (#550).** exiftool
  read a name like `photo 5%.tif` or `trip 50%off.jxl` as a pattern and
  opened a different, missing file without failing, so the encoder's JXL had
  none of the TIFF's EXIF and a TIFF decoded from such a JXL had no metadata
  at all. Present since at least v2.16.2; found by the real-photo battery,
  whose hostile file name ends in `5%`. Such sources are now copied through a
  container with a plain name.
- The wizard asks the distance for film scans in the encoder's advanced
  options and the `--on-scan` policy with the recompressor's other policies;
  presets keep both.
- **2794 tests** (57 new in `tests/test_scan_lossless.py`, 55 of them failing
  against v2.17.0_beta1, the other 2 guarding what must not change; 3 in
  `tests/test_percent_in_names.py`, 2 failing against it); the real-photo battery passes.

## v2.17.0_beta1

**Released 2026-10-23 as a pre-release, superseded by v2.17.0** (which ships
all of it). Film scans come back the way their scanner software
expects them (round 64). One default changes: see
[Upgrading](../upgrading.md#v2170-thumbnail-pages-are-kept-by-default-film-scans-are-lossless).

- **The XMP is copied as one block (#548).** The encoder, the decoder and the
  recompressor copied the XMP field by field, which keeps only what exiftool
  can write. SilverFast stores its IR and dust-removal (iSRD) settings in a
  namespace of its own that exiftool can read but not write, so a scan
  archived and decoded back lost them, and SilverFast no longer saw an IR
  channel. The source's XMP now goes across whole, before the toolkit's own
  edits (encode record, markers, history), which still apply. The
  transcoder's JPEG/PNG outputs keep the field copy.
- **Private TIFF tags are kept (#549).** Tags with a code of 32768 and up that
  exiftool cannot copy — SilverFast writes an id and the film name — are
  recorded as `jxlphoto-tifftag` markers and written back on the same page
  by the decoder. Byte-sized types up to 4 KB each; a page with a larger one
  keeps none, and the log says so.
- **Thumbnail pages are kept by default** (`--thumbnail-mode auto`). A
  multi-page TIFF's embedded preview is archived as `_page1_thumbnail.jxl`
  and comes back in the decoded TIFF: SilverFast shows "Loading..." instead
  of the picture for a scan without it. Capture One's export previews are
  still left out (`THUMBNAIL_DROP_SOFTWARE`, editable). New mode `scans`
  keeps them only for scanner software (`SCANNER_SOFTWARE`, editable) or an
  IR page; `exclude` is the old default. An archive written without the
  thumbnail keeps that layout on a sync run (adding a lone page would split
  its group); `--overwrite` adds it. A thumbnail page the encoder cannot
  encode (the decoder's own JPEG preview) is left out instead of failing.
- Checked on the two real scans: three pages back with the right roles,
  identical pixels (lossless), every SilverFast XMP field identical, both
  private tags, the ICC profile — also after recompressing the masters — and
  SilverFast recognises the IR channel, iSRD and the icon.
- **2731 tests** (17 new, most with real codecs in a hostile folder); the real-photo
  battery passes.

## v2.16.2

**Released 2026-10-23, superseded by v2.17.0.** Supersedes v2.16.1. One hardening fix (round 63);
nothing to do when upgrading.

- **The transcoder's checksum lock waits instead of giving up (#547).** A
  JPEG → JXL run records each JXL's checksum in `checksums.md5`, which its
  delete gate reads, under a lock file. On Windows, creating that lock file
  while another worker is still deleting its own copy fails with ACCESS
  DENIED rather than "already exists". The transcoder took that as a hard
  failure: the line was dropped and, with `--delete-source`, the JPEG was
  kept (`KEEP (MD5 not confirmed)`). It now waits for the lock as it always
  did for a held one, within the same 10 seconds. Nothing was ever deleted
  wrongly; a JPEG that should have gone stayed. Found by the real-photo
  battery run against the Windows program (2 of 25 JPEGs kept), reproduced
  by a 16-thread stress test.
- The README's table of contents links to the current "What's new" again
  (v2.16.1 left it pointing at the v2.16.0 heading).
- **2632 tests**; the real-photo battery passes.

## v2.16.1

**Released 2026-10-23, superseded by v2.16.2.** Supersedes v2.16.0. One hardening fix (round 62);
nothing to do when upgrading.

- **Temps of an interrupted run are cleaned up (#546).** Each output is
  written to a `<uuid>_<name>.tmp` beside it and renamed into place. A run
  killed in between (an idle-timeout kill, Ctrl+C, a power cut) left that
  temp behind; nothing ever adopted it as a photo, but nothing removed it
  either, and it can be as large as the master. Every script now removes,
  right after planning, the leftover temps of the outputs it is about to
  write, and says so in the log. Only those: another output's temp,
  a file without the 32-hex-digit prefix and anything in a dry run stay.
  Found by the real-photo battery's kill test, when the kill landed in the
  milliseconds between a finished master and its rename.
- **2629 tests** (14 new, real codecs in a hostile folder); the real-photo
  battery passes.

## v2.16.0

**Released 2026-10-22, superseded by v2.16.1.** Supersedes v2.15.2. Fast Explorer thumbnails for
lossless JXLs, a menu tip about thumbnails, and two display fixes found by
driving the wizard in a real console (round 61). One default changes (see
[Upgrading](../upgrading.md#v2160-lossless-outputs-carry-a-small-explorer-thumbnail));
otherwise nothing to do.

### Explorer thumbnails (`EXPLORER_THUMBNAIL`, `--explorer-thumbnail`, menu option 9)

Windows Explorer has to decode a JXL to show its thumbnail. A lossy JXL keeps
a 1:8 preview of itself near the start of the file, which
[jxl-thumb](https://github.com/rsilvabr/jxl-thumb) reads in about 50–75 ms. A
lossless one has none: its thumbnail means decoding the whole file, about
1.8 s per 45 MP photo on a hard disk — three minutes for a folder of 100.

The encoder now stores a small JPEG of the image inside its outputs — every
output when jxl-thumb is installed for the user, **lossless** ones otherwise:
768 px on the long side (the largest size Explorer asks for its icon views),
converted to sRGB from the photo's own profile. jxl-thumb 0.2.0 shows it in
about 2 ms.

- **Where:** in a box of the JXL container of its own (an ISO BMFF `uuid`
  box, the format's way to carry a program's private data), right before the
  image data. Other programs skip it; exiftool edits keep it. Not in the
  EXIF: a 768 px JPEG does not fit a JPEG's 64 KB EXIF segment, and djxl,
  which copies a JXL's EXIF into the JPEG it writes, failed on such files
  ("Bogus marker length") — found by the real-photo battery while this
  release was being prepared.
- **Never stale:** the box records a fingerprint of the image data it was
  made from (`jxlphoto-thumbnail:v1:<bytes>:<hash>`); jxl-thumb shows the
  thumbnail only while it still matches the file.
- **Measured:** 100 photos of 45 MP on a hard disk, cold: a lossless folder
  176 s → under 2 s. On an SSD, warm, per file: lossless 1100 → 1.7 ms,
  lossy 52–76 → 1.7 ms. Cost: ~90 KB per file, ~2 s per 45 MP lossless
  encode and ~1.2 s per lossy one (djxl + ImageMagick). Small files get none: an image no
  larger than the thumbnail, or a thumbnail over 10% of the file
  (`EXPLORER_THUMBNAIL_MAX_SHARE`) — they decode fast anyway.
- `EXPLORER_THUMBNAIL = "auto"` (default): every output when jxl-thumb is
  Explorer's handler for `.jxl` (one registry read per run; the log says
  so), lossless outputs otherwise; `"on"`: every output; `"off"`: none.
  `JXLPHOTO_JXL_THUMB=1/0` overrides the check. In the recompressor it is
  added after the keep-smaller decision, so it never decides it. Same setting and `--explorer-thumbnail` in the
  encoder and the recompressor; `EXPLORER_THUMBNAIL_SIZE = 768`.
- **Existing files:** `jxl_recompressor.py --refresh-explorer-thumbnails`
  (menu option 9) stores, renews or removes them in place without
  re-encoding. Each file is edited through a verified copy (the whole image
  data compared byte for byte) and **keeps its modified date**, so the
  encoder's sync still sees a TIFF re-exported since as newer.
- A re-encode never inherits the source's thumbnail; the decoder's TIFFs and
  the transcoder's JPEG/PNG outputs never carry one. `jbrd` files are never
  touched.
- The thumbnail's colour conversion follows the decoder's rule: djxl is not
  asked for a colour space (asked, it converts a lossless file too while
  `--icc_out` still names the original profile); ImageMagick converts from
  what `--icc_out` reports.

### Menu tip about Explorer thumbnails

On Windows, when no thumbnail handler for `.jxl` is installed (neither
jxl-thumb nor Microsoft's JPEG XL extension), the menu shows one line pointing
at jxl-thumb, on every start — someone new to JXL meets the problem only
later, in Explorer. It disappears once a handler is installed, option 4 turns
it off, and it never shows in `--run-preset` runs. `JXLPHOTO_THUMBNAIL_TIP`
replaces or (empty) silences it.

### Round 61 — the wizard in a real console (#544, #545)

- A bracketed word starting with a lowercase letter (`[test]`, `[final]`)
  disappeared from paths on the wizard's screens — rich read it as a style
  tag. Display only; the runs used the right paths. `[FINAL]` was never
  affected (#544).
- End of input at a wizard prompt (Ctrl+Z then Enter, or Ctrl+C on Windows at
  an unlucky moment) ended in a traceback; it now cancels like Ctrl+C (#545).

2615 tests; the real-photo battery passes (116 checks, with a new
section for the Explorer thumbnails on a real photo).

---

## v2.15.2

**Released 2026-10-22, superseded by v2.16.0.** Supersedes v2.15.1. Rounds 59–60, 3 fixes, from two
audits that ran the real files through every script inside a hostile folder,
then the presets end to end and runs killed mid-write. One command line changes
(see [Upgrading](../upgrading.md#v2152-a-deleting-transcoder-run-leaves-jxls-alone-unless-told-to-decode));
otherwise nothing to do when you upgrade.

### Paths of 260 characters or more (#541)

cjxl and djxl cannot open a path at or past 260 characters, even with Windows
long paths enabled. Every script first writes its output as a temp file
beside the final name, about 50 characters longer than the source path, so a
source path of around 210 characters was enough for the file to fail with
"Could not write jxl file". Nothing was lost: the file was reported as an
error and its source kept. In the owner's library 1459 files (mostly old JPEG
backups) were long enough.

All four scripts now hand such paths to cjxl and djxl with the Windows
extended-length prefix (`\\?\`), which both accept, Japanese included.
exiftool already handled long paths, and ImageMagick only ever sees short
temp paths. Measured on a 320-character path with libjxl 0.12.

### A deleting auto-mode transcoder run works in one direction (#542)

Auto mode converts both ways in one folder: JPEGs to JXL, JXLs back to JPEG.
A folder run with `--delete-source` (and `--delete-confirm-off`, as in a
scheduled task) on a folder holding camera JPEGs next to TIFF-encoder masters
decoded each master (a lossy JXL, no `jbrd`) into an 8-bit JPEG and deleted
it. The next run of the same command transcoded that JPEG to JXL and deleted
the JPEG, leaving a JPEG-quality copy where the 16-bit master had been.
Lossless archives flipped back and forth the same way (bit-exact, but every
run rewrote the folder).

Such a run now converts only JPEGs and PNGs and logs how many JXLs it left
alone. `--from-jxl` asks for the decode direction (every JXL), `--decode` for
the lossless recovery of `jbrd` JXLs. The
`jxl_photo.py` workflows were not affected: they always name their direction.

### A derivative run names the files it wrote nothing for (#543)

A derivative (`--output-icc`, `--resize`, `--sharpen`) of a master already at
the requested distance, or a finer one, is classified like any recompression
("downgrade"), and its policy answer `copy` becomes a skip, because a
verbatim copy is not the derivative. That is documented, but the run reported
those files among the ordinary skips: "Done: 0 recompressed | … | 2 skipped",
exit 0, and the wrapper's "1 ok", with the derivative folder empty. After the
Done line such a run now warns how many files got no derivative and which
`--on-*` option writes them. Found by running the SRGB preset over masters
encoded at d=0.5; with the usual masters (d=0.05) it never happens.

### Tests and the real-photo battery

- `tests/test_long_codec_paths.py` and `tests/test_auto_delete_one_direction.py`
  (real codecs) fail against v2.15.1.
- The battery runs every check inside a hostile folder (Japanese, `[ ]`, a
  space, `%`, on another drive than `%TEMP%`). It also covers hostile file
  names and a path past 260 characters in all four scripts, the features of
  v2.9–v2.15 combined and fed their own output, and three new fixture sets
  from the owner's library: exports from 18 cameras, 23 film scans and 25
  JPEG structures.
- `tests/test_derivative_policy_skip_warning.py` (real codecs) fails without
  the fix.
- The battery runs copies of the owner's four presets (SYNC PHOTOS, SRGB,
  MOBILE, OUTTAKES JPEG) through `jxl_photo.py --run-preset` over manifests,
  on a library laid out like theirs inside the hostile folder: each twice
  (the second run changes nothing), then after a re-export (exactly its
  master, sRGB and mobile file are redone) and a renamed event folder
  (nothing re-encoded, thanks to `--restamp-then-sync`).
- It kills the encoder (`--delete-source`), the in-place recompressor and the
  transcoder (`--delete-source`) with their whole process tree in the middle
  of a write: no truncated file, no source gone without its output, and the
  next run (with `--delete-skipped`) finishes the job.

## v2.15.1

**Released 2026-10-17, superseded by v2.15.2.** Supersedes v2.15.0. Two hardening fixes found by an
external review of v2.15.0 (round 58, 2 fixes). Both need an unusual setup;
nothing to do when you upgrade.

### `--delete-skipped` checks the source's bytes, not only its path (#539)

`--delete-skipped` deletes a source whose output already exists, on the
strength of that output's provenance marker. The marker records the source's
path (`jxlphoto-src`) and a hash of its bytes (`jxlphoto-srcsum`), but the
gate returned as soon as the path matched — even with `--provenance content`.
A source replaced in place by a different file with an OLDER date than its
output (a restored backup, a copy that kept its timestamps) was skipped by
smart sync, and the output of its old version then certified its deletion.

The delete gates of all four scripts (encoder, decoder, the transcoder's
lossy directions, recompressor) and their dry-run previews now also require
the recorded hash to match the source as it is now. A source that changed is
kept with a log line saying so; rebuild its output with `--overwrite`. The
overwrite guard is unchanged: it still matches by path, so a re-exported
TIFF is re-encoded as before.

One side effect, fail-closed: `--restamp-moved`, `--restamp-then-sync` and
`--provenance adopt` rewrite a master's record, which changes its bytes. A
TIFF or lossy JPEG decoded from that master before the rewrite no longer
proves it, so the decoder's and the transcoder's `--delete-skipped` keep such
a master until it is decoded again with `--overwrite`.

### In-place recompression checks that the source is still the one it read (#540)

An in-place recompression (mode 0 into its own folder, mode 8) replaces each
source with its verified re-encode through an atomic `os.replace`. It did not
check that the source was still the file it had read: a version written by
another program during the re-encode was replaced by the re-encode of the old
one. The replacement is now refused for a source that changed (`REPLACE
REFUSED, source kept`, counted as an error; the next run re-encodes the new
version), and a multi-page document checks every page before replacing the
first, so it is never left split across two versions.

Six new real-codec tests (`tests/test_stale_archive_gate.py`) fail against
v2.15.0. **2563 tests**; battery 64/64.

---

## v2.15.0

**Released 2026-10-16, superseded by v2.15.1.** Supersedes v2.14.0. A scheduled sync can fix the
records of renamed folders by itself; the D50 patch decides from the profile;
a quiet nightly sync skips the space estimate (rounds 56–57, 2 fixes).

### `--restamp-then-sync` (encoder)

A scheduled sync can fix the records of renamed folders and sync in the same
run: `--restamp-then-sync` does the `--restamp-moved` rewrite first (masters
whose TIFF is unchanged, matched by `jxlphoto-srcsum`, without re-encoding and
with the file date kept) and then continues as `--sync`. The restamp runs
before the overwrite guard, so a TIFF that was only touched after the rename is
re-encoded instead of refused; a photo renamed AND edited is still left to the
guard. It is opt-in, reads the record of every existing master (one batched
exiftool read), writes no `xmpMM:History` entry, and is refused with
`--delete-source`, `--delete-skipped`, `--overwrite` and `--restamp-moved`
(exit 2): a record rewritten in a run must never decide a deletion in it.

### The D50 patch's `auto` decides by the profile (encoder)

`--d50-patch auto` no longer reads the EXIF Software tag (one exiftool call
per TIFF). It patches only a near-miss illuminant — each of X, Y, Z within
4/65536 of the spec bytes; in practice Kodak's ProPhoto.icm, whose Z is off by
2/65536 — decided from the ICC bytes already in memory. Checked against the 340
profiles installed on the owner's machine: 338 exact, ProPhoto.icm the only
near miss. A profile far from D50 (Capture One's
`PhaseOne RGB(Trinitron G18 D50).icm`) is left as it is and counted as "other
illuminant". `D50_PATCH_SOFTWARE_LIST` is removed. See
[upgrading](../upgrading.md#v2150-the-d50-patch-decides-by-the-profile).

### The space preflight counts only what the run writes (encoder, recompressor)

The advisory free-space estimate used to count every planned file, the
up-to-date ones of a sync included: on 2026-10-13 it sampled three crops and
projected 193 GB for a sync that re-encoded 164 of 1 344 photos. It now counts
only the files the run will write (the same date comparison the run makes), so
a quiet sync skips it and a busy one gets an estimate that means something. It
still only warns, never blocks.

### Fixes

- On a very busy disk the planning phase could give up reading the markers of a
  large library, and skip the provenance check for those files. A batch now
  stops only when exiftool stops responding (`EXIFTOOL_BATCH_STALL = 180` s
  without output) or after `EXIFTOOL_BATCH_TIMEOUT = 1800` s in all, not after
  a fixed 180 s (all four scripts,
  [#537](bug_tracking_since_v1.0.md#round-56--planning-time-exiftool-batches-on-a-slow-disk-2026-10-16)).
- The wizard no longer passes a JPEG quality to PNG outputs, and when a run
  carries no distance, effort or quality of its own it now uses the scripts'
  settings instead of a copy of their shipped values (wrapper,
  [#538](bug_tracking_since_v1.0.md#round-57--the-wrappers-last-literal-fallbacks-2026-10-16)).

**2556 tests**; the real-photo battery passes (64 checks).

---

## v2.14.0

**Released 2026-10-13, superseded by v2.15.0.** Supersedes v2.13.0. Renamed folders no longer have to
end in a refusal, and resized derivatives use far more workers (round 55, 4
fixes).

### The overwrite guard can be turned off (`--no-overwrite-guard`)

Every output records the full path of the file that made it
(`jxlphoto-src`), and every run refuses to overwrite an output made from
another path. That protects the only copy of a photo when an earlier run
deleted its source and a different photo with the same name lands on the same
output. A renamed or moved folder changes the path too: renaming alone breaks
nothing (the next sync skips), but re-exporting a photo after renaming its
folder, or a full `--overwrite` rebuild, was refused.

For libraries whose sources are never deleted, the guard can now be turned off:
`--no-overwrite-guard` in all four scripts, `OVERWRITE_GUARD = False` at the top
of each, or "Overwrite guard: off" in the wizard (saved in the preset). Each
overwrite it would have refused is logged. Turning it off only lifts that one
refusal: a lossless JPEG archive of a different JPEG, an original TIFF master
or an edited decode, a file a derivative run did not write, and every delete
gate stay as they were. The guard off together with `--delete-source` is
refused (exit 2) — that is the combination that could lose a photo.

The refusal message now says what happened, the two likely causes (a renamed
folder, or another photo with the same name), what to do about each, and links
to [Renamed folders and the overwrite guard](../behavior_and_limitations.md#renamed-folders-and-the-overwrite-guard).

### `--restamp-moved` (encoder)

For those who keep the guard on: after renaming a folder, one run with
`--restamp-moved` rewrites the path record of every master whose TIFF is
unchanged (its content hash still matches), in seconds and without
re-encoding. Pixels, file dates and History stay as they are, so derivative
runs do not redo those masters. Masters whose TIFF was already edited are
listed and left alone.

### Resized derivatives use many more workers (#535)

The recompressor's memory cap sized every cjxl by the source image, so a
2048 px derivative of a 45 MP master was budgeted as a 45 MP encode at d=1 e=9
— about 11 GB each, 6 workers on a 42 GB machine. It now budgets the encode by
the size cjxl really writes (~3 MP), and the full-size decode and resize as
before: 27 workers on the same machine.

### Fixes

- **#532** The encoder and the decoder warned that `--provenance` "has no
  effect without `--delete-source`" (and the encoder "in mode N"). Wrong since
  v2.8.0, when every run started checking the outputs it overwrites; the
  warnings are gone.
- **#533** The wrapper passed a saved `--provenance` choice to the child only
  when the run deleted sources.
- **#534** The `--provenance adopt` stamp edited the master directly: it gave
  the JXL a new date (derivative runs then redid it) and left the EXIF after
  the codestream, where IrfanView does not see it. It now goes through a temp
  copy, the box reorder, an integrity check and a read-back, and keeps the
  date.
- **#535** The memory cap above.

## v2.13.0

**Released 2026-10-13, superseded by v2.14.0.** Supersedes v2.12.0. Files now say which version of
the toolkit wrote them, and one hardening fix (round 54).

### Each output records the toolkit version (`xmpMM:History`)

Every file the four scripts write gains one entry in `xmpMM:History`, the
standard XMP field Lightroom, Photoshop and Capture One already use:
`Action` (`converted`, or `derived` for a derivative), `When`,
`SoftwareAgent` = `jxl-photo 2.13.0 (https://github.com/rsilvabr/jxl-photo)`
and `Parameters` = the script and the conversion
(`jxl_tiff_encoder: from image/tiff to image/jxl`). Entries the file already
had are kept, so a master encoded from a Capture One export, then
recompressed, reads as three steps. The entry is written by the script that
actually ran, so a folder with scripts from mixed releases still records the
true version of each file. When a bug only affects some versions (as
v2.0.0–v2.0.3 did with `--repair-jbrd`), the affected files can now be found
with one exiftool filter.

It rides on an exiftool call each script already makes — no extra process
per file — and nothing in the toolkit reads it back: no gate, policy or `gen=`
calculation depends on it. Not written: the `jbrd` container and the
bit-exact JPEG reconstruction (XMP would break them), verbatim copies,
`--strip`, and the decoder's ICC strategy `none`. Details:
[What jxl-photo writes into your photos](../metadata_written.md#processing-history-xmpmmhistory).

A side effect worth knowing: since each write carries its own timestamp, two
runs over the same source no longer produce byte-identical files. A backup
that compares hashes sees an `--overwrite` re-run as a changed file.

### `--version` and the mixed-versions warning

All five scripts print `jxl-photo 2.13.0` with `--version`; the version is
also the first line of every log. `TOOLKIT_VERSION` is the same in all five
and is bumped on every release, even when only one script changed. At
startup the wrapper warns, without blocking, when a script in its folder
carries a different version than itself — a copy forgotten during an update.

### The recompressor no longer doubles the lists it appends to (#531)

cjxl carries the source's XMP into its output, and the recompressor then
copied the same XMP again with exiftool; wherever that call also appended to
a list, exiftool added the copied list to the carried one. A third-party JXL
with its own `dc:Relation` values came back with each of them twice next to
the new `jxlphoto-origin` (since v2.10.0), and the new History entry would
have doubled the History on every run. Masters written by the toolkit were
never affected. cjxl now runs with `-x strip=xmp`, so exiftool rebuilds the
XMP alone, as in every other script. As a result, an XMP field in a
namespace exiftool does not know (rare; some third-party apps) is no longer
carried through a recompression, which was already the case for the
encoder, decoder and transcoder.

Proved against v2.12.0: a `cjxl -d 1` JXL with
`dc:Relation=urn:example:album-7` recompressed once —
`[album-7, album-7, jxlphoto-origin:jxl-lossy]` before,
`[album-7, jxlphoto-origin:jxl-lossy]` now.

## v2.12.0

**Released 2026-10-12, superseded by v2.13.0.** Supersedes v2.11.0. One
option removed; no other change.

**Removed: `--embed-thumbnail`.** The optional EXIF thumbnail in JXL
outputs was meant for fast previews, but no viewer tested reads it —
Windows Explorer, XnView MP 1.10.5 and IrfanView 4.75 all decode the image
themselves. The encoder no longer writes it; the flag is still accepted and
only logs a warning, so existing scripts and manifests keep working. The
wizard no longer asks about it. Thumbnails already embedded in existing
files are left as they are.

## v2.11.0

**Released 2026-10-11, superseded by v2.12.0.** Supersedes v2.10.0. The first use of the
`jxlphoto-origin` marker, and one hardening fix (round 53).

### The regeneration guard counts the loss before the toolkit (recompressor)

`--on-regeneration` fires when the source already carries two lossy
generations (`gen >= 2`) and the request is lossy — the encoder's own masters
are born at `gen=1`, so their first recompression passes. But `gen=` only
counts the encodes this toolkit recorded. A master made from a JPEG, or from a
lossy JXL of another program, already came out of one lossy step, so the guard
fired one generation late and a third lossy re-encode happened silently.

The guard now adds one hidden generation for origin `jpeg`, `jxl-lossy` and
plain `jxl` (written by v2.10.0, kind unknown — treated as lossy, the side that
only asks): such a file at `gen=1` is treated as `gen=2` for this decision
only. The stored `gen=` never changes; `tiff8`/`tiff16`, `png8`/`png16`/`png`
and `jxl-lossless` sources are unaffected. The origin is read in the planning
batch (the same exiftool call as the encode record), and the skip names it:
`already at generation 1 (+1 before this toolkit: the first master came from
'jxl-lossy')`. An unattended run resolves the default `ask` as skip — see
[upgrading](../upgrading.md#v2110-the-regeneration-guard-can-fire-one-generation-earlier).

Proved against v2.10.0 with the same input: a third-party `cjxl -d 1` JXL
recompressed once (`gen=1`, origin `jxl-lossy`), then again with
`--on-regeneration skip` — v2.10.0 re-encodes it, v2.11.0 skips it.

### `jxl-lossy` / `jxl-lossless` origins

A JXL no toolkit script wrote now gets `jxlphoto-origin:jxl-lossy` or
`jxl-lossless` from the `jxlinfo` header line (`lossy` = XYB, certain loss;
`(possibly) lossless` = the last encode was lossless, the history before it is
unknown). The recompressor already read that bit for its colour route and
discarded it. Plain `jxl` stays for when `jxlinfo` is missing or unreadable.

### One provenance pair in transcoder outputs (#530)

The transcoder copies its source's metadata and then adds its own
`jxlphoto-src`/`srcsum` pair, so a JPEG/PNG decoded from a master carried the
master's pair (naming the TIFF) next to its own, and a JXL re-encoded from it
carried three. Every reader keeps the last value — always the output's own —
so no gate erred; the same exiftool call now removes the copied pairs.

Tests: `tests/test_regen_origin.py` (unit + real-codec; 32 of its 36 tests
fail against v2.10.0, the 4 that pass are the controls). **2399 tests**;
battery 49/49 (two new checks: one provenance pair on a real decode, and a
JPEG-origin photo at `gen=1` meeting the guard).

## v2.10.0

**Released 2026-10-10, superseded by v2.11.0.** Supersedes v2.9.0. One new metadata marker; no
command line changes behaviour.

### Where the first master came from (`jxlphoto-origin`)

The lineage chain (`gen=N | cjxl d= e= | …`) says how many lossy generations a
file had, but not what its first master was made from. Three cases were
invisible: a JXL from another program, recompressed once, looked like one of
our own `gen=1` masters; a master made from a decoded JPEG carried the JPEG's
loss without saying so; and an 8-bit TIFF master's ceiling disappeared once
the decoder dropped `jxlphoto-depth`.

A new token in `XMP-dc:Relation`, `jxlphoto-origin:<value>`, now names it:

| Value | Written by | When |
|---|---|---|
| `tiff16` / `tiff8` | encoder | the TIFF it reads, by its bit depth |
| `jpeg` | transcoder | JPEG pixels re-encoded (`--force-convert` at d > 0) |
| `png16` / `png8` / `png` | transcoder | PNG pixels re-encoded (`png` when the depth cannot be read) |
| `jxl` | recompressor | a JXL that carries nothing from this toolkit |
| `jpeg` | recompressor | a `jbrd` JXL converted with `--jbrd-policy convert` |

Rules:

- **Written once, then carried forward.** An input that already names an
  origin passes the same value on. The decoder copies it into the TIFF (no
  code change there), derivatives keep it (unlike `jxlphoto-src`/`srcsum`), and
  the transcoder's JXL → JPEG/PNG direction copies it, so master → decode →
  re-encode still says `tiff16`.
- **Absent means unknown, never guessed.** An input that carries any other
  `jxlphoto-*` token or a `cjxl d=` record but no origin was written by an
  older version; its output gets no origin. An input exiftool cannot read gets
  none either — the marker never fails a file.
- **Never inside a `jbrd` container** (XMP there breaks
  `djxl --reconstruct_jpeg`); the `jbrd` box already proves a JPEG origin.
  Verbatim copies (policy copies, `jbrd` copies, the keep-smaller fallback)
  change no metadata and gain none.
- Only the encoder's `--strip` suppresses it; `ENCODE_TAG_MODE = "off"` does
  not (it is provenance, not part of the `gen=` chain).
- **Nothing decides from it yet** — no delete gate, `--on-regeneration`,
  `--on-unknown` or `gen` count reads it.

Details: [the encoder README](../README_jxl_tiff_encoder.md#where-the-first-master-came-from-jxlphoto-origin).
The read/decision helpers (`_read_origin_inputs`, `_origin_for_output`) are
parity-pinned in the encoder, transcoder and recompressor; one extra exiftool
read per output (~0.2 s, negligible next to cjxl).

Tests: `tests/test_origin_marker.py` — unit tests plus real-codec runs of the
whole chain (encoder, decoder round trip, foreign/jbrd/derivative recompress,
JPEG/PNG re-encode, decode to JPEG and back). 44 of its 50 tests fail against
v2.9.0; the six that pass assert that no origin is written. **2363 tests**;
battery 47/47 (five new origin checks on real photos).

## v2.9.0

**Released 2026-10-10, superseded by v2.10.0.** Supersedes v2.8.2. Faster recompressor runs on the
big-memory settings, and one small fix (round 52).

### cjxl slots apart from the workers (recompressor)

At effort 7 with distance ≥ 3, effort 8–9 with distance > 0.5 and effort 10,
cjxl encodes the whole image at once, and the memory cap of v2.6.0 lowered
`--workers` so every worker could hold one such encode. But a worker spends
about a third of each file outside cjxl — the djxl decode, the colour/resize/
sharpen recipe, exiftool, the checks — and its cjxl share sat idle meanwhile.
Measured on a real scheduled run (45 MP, `--output-icc sRGB` at d=3 e=9, 3
workers): each cjxl peaked at 12.1 GiB and averaged 8.6 GiB, used about one
CPU core, and only ~2.2 of the 3 encodes ran on average, with 30–40 GB of RAM
free.

The recompressor now caps the encodes, not the workers: at most as many
full-size cjxl as fit run at once (a semaphore around the encode), and the
memory left over pays for extra workers that decode and convert the next
files, so a slot is fed the moment it frees up. The worst case — every slot at
its cjxl peak plus every extra worker at its side-step peak (40 B/px, measured
21.7–25.0) — stays within the budget. The log line becomes `Memory: ~N GB per
cjxl (...), ~M GB per file being prepared | ... | workers W, cjxl at a time S`.
Streaming encodes are unchanged (the side steps cost as much as the encode, so
there is no difference to exploit), and `--verify-roundtrip` never adds extra
workers. The TIFF encoder keeps its cap as it was. See
[Memory and --workers](../README_jxl_recompressor.md#memory-and---workers).

`WORKER_MEMORY_FRACTION` in `jxl_recompressor.py` goes from 0.8 to **1.0**:
the per-cjxl estimate (320 B/px at effort 8+) already sits ~10 % above the
measured peak (286–293 B/px), and the steps around cjxl are now budgeted on
their own. On the 64 GB machine with ~53 GB free, the MOBILE run above goes
from 3 workers to 3 encodes + 3 workers preparing. The encoder keeps 0.8.

### The recompressor's `--output-icc` is reset between runs (#529)

A second `main()` in the same process without `--output-icc` inherited the
first run's target and planned a derivative; only the test suite runs the
script that way (the wrapper uses a subprocess). `OUTPUT_ICC` now starts from
the script's setting on every run, like the other run-scoped settings.

Regression tests: `tests/test_cjxl_slots.py` (the arithmetic, the semaphore,
and two real-codec runs that prove a side step overlaps a held cjxl slot —
they fail against v2.8.2, where the same budget gave a single worker) and
`tests/test_round52_output_icc_reset.py`. **2311 tests**; battery 42/42.

## v2.8.2

**Released 2026-10-09, superseded by v2.9.0.** Supersedes v2.8.1. One wizard fix (round 51).

### The wizard's defaults are the scripts' settings (#528)

The wizard passes a dozen options on each script's command line: the multi-page and thumbnail mode, the thumbnail suffix, the D50 patch, the encode tag, RAM for the PNG intermediate, TIFF compression, bit depth, the JPEG preview, the depth policy, multi-page reconstruction, the provenance check and the recompressor's distance. When it had no remembered answer, it used a copy of the script's shipped value, so an edit at the top of a script was overridden: with `MULTIPAGE_TIFF_MODE = "split_all"`, the wizard still passed `split`, and a film scan's thumbnail page was left out. Each of these defaults now reads the script's own setting. An answer the wizard remembers from an earlier run, or a preset's stored value, still comes first; the wrapper's own settings (workers, quality, effort, the TIFF → JXL distance, the export marker) stay in menu option 4. See [the wrapper's settings](../README_jxl_tools.md).

Every scenario has a regression test that fails against v2.8.1, and a run of the real encoder on a copy of a film scan confirmed the fix. **2278 tests**; battery 41/41.

---

## v2.8.1

**Released 2026-10-08, superseded by v2.8.2.** Supersedes v2.8.0. The low-severity findings v2.8.0 left open from the same audit (round 50, 7 fixes). None of them lost a photo; most are edge cases a normal library never meets.

### A scan's 4th channel keeps its role (#521)

JPEG XL stores a TIFF's 2nd/4th channel as alpha and keeps no TIFF role for it, so the decoder wrote every such channel back as unassociated alpha: the IR channel of an RGB+IR scan (VueScan's RGBI layout, `ExtraSamples=0`) came back as a transparency mask. The pixels were always intact. The encoder now records the page's `ExtraSamples` (`jxlphoto-extrasamples:`) and the decoder restores it. JXLs encoded before v2.8.1 decode as before.

### An edited decode is left alone (#522)

Photoshop keeps a file's XMP when it saves, so a decode you retouched still carried the marker naming its JXL: when the JXL later became newer, a sync decoded over the edit, and `--delete-skipped` could delete the JXL on the strength of the edited TIFF. Each decode now records its pixels (`jxlphoto-pixsum:`); before overwriting one of its own TIFFs, or letting one vouch for a deletion, the decoder compares. An edited TIFF is refused like an original master — `--overwrite` still replaces it. See [An edited decode is not decoded over](../README_jxl_tiff_decoder.md#a-decode-you-edited-afterwards-is-not-decoded-over).

### Smaller items

- **Integrity check (#523):** a codestream split into `jxlp` boxes now has to end with the box marked "last"; a file cut exactly between two boxes no longer passes (encoder, recompressor, transcoder). Hardening — cjxl and exiftool write a single `jxlc` box.
- **Decoder dry run (#524):** `--dry-run --delete-source` previews the JXLs a `--depth 8` or `--basic` decode keeps, instead of counting them as deleted.
- **Transcoder (#525):** `--icc-profile` refuses an input/scanner profile (A2B tables, no B2A) up front, like the recompressor's `--output-icc`.
- **Wizard (#526):** with `[D]` (delete originals) chosen, Step 6 no longer offers a colour conversion, resize or sharpening — a derivative never deletes, so the run would only have been refused after the Step 7 YES.
- **Manifest collision scan (#527):** for TIFF → JXL it now sees split pages: `foto.tif`'s second page writes `foto_page1.jxl`, the same file another row's `foto_page1.tif` writes.

Docs: the upgrade notes, the behaviour and limitations notes and the full changelog moved out of the README, into [upgrading.md](../upgrading.md), [behavior_and_limitations.md](../behavior_and_limitations.md) and this page.

Every fix has a regression test that fails against v2.8.0, using the real codecs where the fix touches what they write. The real-photo battery gained two checks on a real 16-bit decode (an edited TIFF is refused, an untouched one is refreshed). **2261 tests**; battery 41/41.

---

## v2.8.0

**Released 2026-10-08, superseded by v2.8.1.** Supersedes v2.7.0. The 2026-10-08 audit — round 49, 25 fixes — and two features finished after v2.7.0. Nearly all of these need an unusual combination to matter (two photos with the same name in one output folder, a run killed in the middle of a move, a film scan with a scanner profile); every one that could cost a file was first reproduced with copies of real photos.

### Fixed: a plain sync overwrote the archive of a photo an earlier run had deleted (#496–#500)

v2.0.0's fix for colliding names (#268) armed the provenance check only when the CURRENT run had `--delete-source` in a mode that collapses folders. The loss happens on the overwrite, though: run 1 archives `A/foto.tif` and deletes it; run 2 — a sync with no delete flag, which is what every scheduled preset is — writes `B/foto.tif` over `out/foto.jxl`, and photo A exists nowhere. Reproduced with real photos in all four scripts, and in mode 8 too (`foto.tif` and `foto.tiff` both write `foto.jxl`).

Every run now reads, in one batch, the markers of each output it is about to overwrite and **refuses** one whose `jxlphoto-src` names another source (`--provenance content` still accepts the same bytes): exit 1, listed in the failures, previewed by `--dry-run`, `--overwrite` included. A markerless output is overwritten as before. Also refused: a lossless JPEG archive (jbrd) at the encoder's output path, and in the transcoder a jbrd archive whose `checksums.md5` names another JPEG. The decoder's smart sync no longer treats another JXL's decode as "up to date", and the recompressor's warning about a foreign output became a refusal, in every mode.

### Fixed: recompressing a master with a scanner profile changed its colours (#501–#503)

`cjxl src.jxl out.jxl` turned a lossless master whose profile has no native JPEG XL form into a "lossy ICC blob", which the toolkit decodes through linear sRGB — and an input profile with A2B tables but no B2A cannot be converted back faithfully (27 dB on a real scan); a second recompression read that file as linear sRGB and kept the old profile in XMP (18 dB). The real-photo battery ran exactly this chain on the real scan and passed, because it checked markers, not colours. Now: a lossy-blob source is copied verbatim, never re-encoded; a profile with no native form (probed once per run on a 16x16 image) is encoded tagged sRGB with the profile in XMP, as the encoder does; a derivative never converts INTO an A2B-only profile; the decoder still decodes such a blob but keeps the JXL. A new battery check decodes the in-place scan and compares it with the original (47.6 dB).

### Fixed: delete gates (#504–#507, #511–#514)

- A source **re-exported during the run** was deleted unread: each source's size and mtime are recorded before it is read and checked before the unlink (all four scripts).
- The decoder deleted the master after a **degraded decode**: `--none` + `--delete-source` now exits 2, and a page decoded at `--depth 8` from a deeper source, or by `--basic` with a profile other than the XMP one, keeps its JXL.
- Lossy **`--delete-skipped`** in the transcoder deleted the master for any same-named JPEG/PNG; it now requires the output's provenance marker.
- A **JPEG cut in half** passed the integrity check on its EXIF thumbnail's end marker; the check now walks to the end of the main image.
- An image kept in a **SubIFD** (TIFF/EP, DNG layout) was deleted after only its preview was archived; such a source is never deleted.
- Moving an output out of **staging** over an existing one was a truncating copy; it now goes through a temp file in the destination folder and an atomic rename (all four scripts).
- Lossy encodes rewrote the colour wherever a **4th channel** is 0 (an RGB+IR scan's dust); cjxl's `keep_invisible` is now on for such pages.
- A master encoded from a decoded **derivative** was marked as a derivative.

### Fixed: the wrapper (#509, #510, #516–#520)

The `[D]` panel counted the originals before the export marker and subfolder were known (it said 3, the run deleted 2): Step 7 recounts. "Convert to sRGB?" with `[D]` deleted the 16-bit master after an 8-bit sRGB JPEG: a colour conversion is a derivative and never deletes, in the wizard and in the transcoder. Decode mode `none` with `[D]` is refused before the HHMM token. The output folder names follow the scripts' settings; the idle-timeout kill takes the codecs down with the child; the manifest recap says when a killed entry's deletions are missing from the total; Auto Mode looks at every export folder before recommending mode 7. The `--delete-skipped` texts say what really backs the delete (#508).

### New since v2.7.0

- **`--workers` capped by the smaller of commit and physical RAM** (encoder, recompressor): `WORKER_MEMORY_LIMIT` = `both` (default), `commit` or `physical`; the `Memory:` line says which one decided.
- **A lower effort no longer re-derives the derivatives** (recompressor): at the same distance only a better-ranked encode re-derives (`REDERIVE_ON_LOWER_EFFORT`, `--rederive-on-lower-effort`), and a streamed encode is marked `s` in the recipe (`sRGB/d3e9s`).
- The measured cost of `--buffering 1` (#480): at effort 8–9 a streamed encode is effort 7's file.

Every fix has a regression test proven to fail against the pre-fix code, most of them running the real codecs on real files. The real-photo battery (39 checks) passes. Full list: [bug tracking](bug_tracking_since_v1.0.md) (rounds 48–49, #480, #496–#520) and [new features](new_features_since_v1.0.md). **2155 tests.**

---

## v2.7.0

**Released 2026-10-06, superseded by v2.8.0.** Supersedes v2.6.2. One new recompressor option, one fix in all four scripts and one to the recompressor's log.

### New: derivatives are re-derived when distance/effort change

A recompressor derivative (`--output-icc`, `--resize-*`, `--sharpen`) records its recipe in `XMP-dc:Relation` as `jxlphoto-derived:<recipe>`, and a `--sync` run re-derives it when the recipe changes. Distance and effort were not part of that record, so changing a preset from d=3 e=7 to d=4 e=9 left every existing derivative with the old settings: the sync skipped them all. The record now ends in the encode settings (`jxlphoto-derived:sRGB/d4e9`), and a sync run re-derives a derivative whose distance or effort differ from this run's.

- `REDERIVE_ON_ENCODE_CHANGE` (default `True`) at the top of `jxl_recompressor.py`, or `--rederive-on-encode-change` / `--no-rederive-on-encode-change` per run. The wizard asks in Step 6A and presets remember the answer.
- A distance below cjxl's floor is recorded as the floor, so 0.01 and 0.05 are not "a change".
- **Derivatives written before v2.7.0 carry no distance/effort and are never re-derived for it.** The run says how many it saw; one `--overwrite` run refreshes them.

See [Derivatives: colour conversion, resize and sharpening](../README_jxl_recompressor.md#derivatives-colour-conversion-resize-and-sharpening).

### Fixed: a stalled exiftool turned good files into errors, reported as a codec timeout (#478)

Every per-file exiftool call (metadata copy, source-profile read, markers, thumbnail) ran with a fixed 15–180 s limit, while the codecs get 900 s. A scheduled run of 17 recompressor workers on 45 MP files over a hard disk lost twelve consecutive derivatives within 40 seconds of each other, during a few minutes when the whole machine slowed down. The recompressor reported each one as `codec timed out after 900s`, although what had timed out was exiftool, at 60 or 120 s. No partial output was left, and the next sync run converts them.

All four scripts now give those calls `EXIFTOOL_TIMEOUT`, a new setting at the top of each script defined as its codec timeout, so editing the codec timeout moves both. The planning-time batch reads keep their own limit. The recompressor's error now names the tool and the limit that fired (`exiftool timed out after 120s`).

### Fixed: the planning phase was announced, but still silent for minutes (#479)

v2.6.2 announced the planning phase and timed it, but in between the recompressor read the encode records in exiftool batches of 400 with nothing on screen: a 681-file run on a hard disk still sat ~4 minutes on one line. It now counts them and estimates the time left, paced like the folder scan (quiet while it is fast, then at a growing interval up to 60 s):

```text
Planning 1355 file(s): reading each one's encode record and checking for a jbrd box — on a hard disk this can take several minutes...
  Encode records: 100/1355 read (18s, ~4m left)
  Encode records: 200/1355 read (35s, ~3m left)
  ...
  Encode records: 1200/1355 read (3m31s, ~27s left)
Planned in 3m58s (encode records 3m58s, jbrd check 0s, output checks 0s)
```

Batches are now 100 files, so the count moves every 20–30 s on a hard disk; the extra exiftool starts add ~3.5 s over 3 327 files.

Every change has a regression test proven to fail against the pre-fix code, including a real-codec run of the re-derive sequence. The real-photo battery (36 checks) passes. Full list: [bug tracking](bug_tracking_since_v1.0.md) (round 47, #478–#479) and [new features](new_features_since_v1.0.md). **2038 tests.**

---

## v2.6.2

**Released 2026-10-05, superseded by v2.7.0.** One fix to the recompressor's log; nothing changes in what the tools write.

### Fixed: the recompressor planned for minutes with nothing on screen (#477)

Before the first `[1/N]` line the recompressor decides what to do with every file: it reads each JXL's encode record with exiftool, walks its boxes for a `jbrd` (a JPEG that must stay bit-exact recoverable) and checks the outputs that already exist. Every file is opened at least twice, and on a hard disk that costs ~0.15–0.25 s per file. The scheduled runs over a photo library on an HDD sat after `JXLs found` for 3 minutes (681 files) and 13 minutes (3 327 files) with nothing on screen — indistinguishable from a hang. The log now announces the phase and reports where the time went — measured on the same hard disk:

```text
Planning 1355 file(s): reading each one's encode record and checking for a jbrd box — on a hard disk this can take several minutes...
Planned in 3m58s (encode records 3m58s, jbrd check 0s, output checks 0s)
```

Practically all of it is the exiftool read of each file's record. See [Planning takes a while on a hard disk](../README_jxl_recompressor.md#planning-takes-a-while-on-a-hard-disk). The encoder's and decoder's real logs showed no such gap, so they are unchanged.

The fix has a real-codec regression test proven to fail against the pre-fix code. The real-photo battery (33 checks) passes. Full list: [bug tracking](bug_tracking_since_v1.0.md) (round 46, #477). **1998 tests.**

---

## v2.6.1

**Released 2026-10-05, superseded by v2.6.2.** The fix for hung workers reaches every script, error messages keep the line that says what failed, and the test suite stops filling `Logs\`. Nothing changes in what the tools write.

### Fixed: the encoder, decoder and transcoder could still hang on a codec call (#473)

v2.6.0 stopped `capture_output=True` from starting reader threads, which can block forever when memory runs out, in the recompressor and in every `exiftool` call. The codec calls of the other three scripts still used it: the TIFF encoder's `cjxl` (including the `--ram` path that pipes the image through stdin), the decoder's `djxl`/`magick` and the transcoder's `cjxl`/`djxl`/`magick`. Every one of them now captures its output through temp files, so no thread is created. The only calls left on `capture_output` are the one-time version probes at startup, on purpose: if they failed they would only report "version unknown", but that would quietly switch off the libjxl 0.12 paths (`--reconstruct_jpeg`, `--buffering`).

### Fixed: error messages showed the tool's banner instead of the error (#473)

When `cjxl`, `djxl` or `magick` fails, the error message in all four scripts now keeps the last 200 characters of the tool's output, not the first. cjxl and djxl print their version banner first, so the line that said what failed used to be cut off. This includes the transcoder's JXL → JPEG/PNG conversions that go through ImageMagick.

### Fixed: `--multipage-mode ignore` lowered `--workers` for nothing (#474)

The memory cap of v2.6.0 sizes each worker from the largest image in the batch. In `ignore` mode the encoder never recorded the page size, so the cap assumed 60 MP for every file and could lower `--workers` far below what small pages need. It now reads the real size.

### New: `JXLPHOTO_LOG_DIR`, and the test suite no longer writes into `Logs\` (#475)

Set the environment variable `JXLPHOTO_LOG_DIR` to move every log folder (the wrapper's and each script's, including `rejected_files.log`) elsewhere. Unset, logs land in `Logs\` next to the scripts as before. The test suite and the real-photo battery set it, so running them no longer adds hundreds of files to `Logs\` (it had grown to ~26 000, synced by OneDrive along with the repository). Those old test logs can be deleted by hand.

### Docs: what a blank *Start in* really does (#476)

The scheduling guide said a blank *Start in* field puts the logs in `C:\Windows\System32`. It doesn't: the logs always land next to the scripts. What happens is that the task cannot find `jxl_photo.py` and every run fails at once with exit code 2, the same code as "no such preset". The [guide](../README_jxl_tools.md#running-a-preset-unattended-task-scheduler--cron) now says so.

The test suite was also cleaned up:

- tests that compared settings against the shipped defaults now read the values at the top of the scripts, so editing a setting no longer breaks them;
- patches that leaked when a test failed now undo themselves;
- two tests now check what their names promise;
- eight tests that only checked comments or removed code are gone;
- one test that failed when antivirus held a file now waits for it;
- the multi-page tests encode their scan once instead of twelve times.

Every fix has a regression test proven to fail against the pre-fix code, including a real run of all four scripts that fails if any codec call starts a reader thread. The real-photo battery (33 checks) passes. Full list: [bug tracking](bug_tracking_since_v1.0.md) (round 45, #473–#476). **1992 tests.**

---

## v2.6.0

**Released 2026-10-05, superseded by v2.6.1.** `--workers` is capped by memory, a worker can no longer hang before its own timeout, and scheduled runs keep their window open.

### Fixed: `--workers` could ask for more memory than the machine has (#470)

`cjxl` (libjxl 0.12) normally **streams**, about 1.5 GB per worker on a 45 MP photo. At **effort 7 with distance ≥ 3**, **effort 8–9 with distance > 0.5**, **effort 10** or **`--buffering 0`** it encodes the whole image at once: 3.6 GB per worker at effort 7, 12.4 GB at effort 8+. A scheduled recompressor preset at d=3 e=7 with 30 workers asked for ~107 GB on a 64 GB machine; 314 of 681 files failed.

The TIFF encoder and the recompressor now estimate each worker's peak from the **largest image in the batch** and the encode settings, and lower `--workers` so the jobs fit in `WORKER_MEMORY_FRACTION` (0.8) of the memory the system can still commit (RAM + pagefile). The log shows the estimate (`Memory: ~3.8 GB per worker (whole-image encode, 45 MP, d=3.0 e=7) | 40.0 GB available | workers 8`) and warns when it lowered the count, with the remedy: `--buffering 1` keeps any setting on the streaming path for files ~2 % larger. Throughput barely grows past ~8 workers anyway (0.61 files/s at 8, 0.73 at 16). `WORKER_MEMORY_FRACTION = 0` turns the cap off. See [Memory and --workers](../README_jxl_recompressor.md#memory-and---workers).

### Fixed: a worker could hang forever, before its subprocess timeout (#471)

On Windows `capture_output=True` starts two reader threads per call; when memory ran out, a thread could die while starting, and `Thread.start()` then waited forever, before `subprocess.run` had armed its timeout. That run hung 60 minutes until the wrapper's watchdog killed it, and the presets after it never ran. Output is now captured through temp files, so no thread is created, in the per-file `exiftool` calls of all four scripts and in every `djxl`/`magick`/`cjxl` call of a recompressor worker (the encoder's, decoder's and transcoder's own codec calls follow in a later release).

### Fixed: out-of-memory failures said what failed, and the summary names them (#472)

The recompressor's error messages kept the first 200 characters of a tool's output, and cjxl prints its version banner first: a third of that run's errors were logged without the line that said what failed. They now keep the last 200 characters. A run whose errors look like the system ran out of memory ends with `N error(s) look like the system ran out of memory — lower --workers or WORKER_MEMORY_FRACTION, or use --buffering 1`.

### Docs: keep a scheduled run's window open

A scheduled task run with `cmd /c` closes its window the moment it ends, failures included, so a preset that starts failing goes unnoticed until someone opens the logs. Every scheduling example now uses `cmd /k`: the window stays open with the summary and any error until you close it. See [Keep the window open](../README_jxl_tools.md#keep-the-window-open--or-a-failed-run-goes-unseen), including why an open window makes Task Scheduler skip the next run until you close it.

Every fix has a regression test proven to fail against the pre-fix code, including a real-codec check of libjxl's whole-image threshold and a test that fails if any exiftool call starts a thread. The real-photo battery (30 checks) passes. Full list: [bug tracking](bug_tracking_since_v1.0.md) (round 44, #470–#472). **1977 tests.**

---

## v2.5.0

**Released 2026-10-02, superseded by v2.6.0.** Folder exclusion, and the fixes of the round-43 audit of the whole repo.

### New: `--exclude-folders`

`jxl_tiff_encoder.py` and `jxl_tiff_decoder.py` take a `;`-separated list of folder **names** to leave out of discovery: `--mode 8 --exclude-folders "_EXPORT;temp"` archives a shoot in place without touching its export trees. Names match whole folder segments, case-insensitive, only **below** the input folder (pointing a run AT `_EXPORT` still works); paths are refused. The wizard asks for it in the TIFF ↔ JXL directions (Enter reuses the last answer), the delete panel counts what the scripts will really see, and manifests carry an `ExcludeFolders` column (empty keeps the run's value, `-` removes it for that row).

### Fixed: `--delete-skipped` could delete a master on the strength of another photo's archive (#439)

The skipped path of the delete gate now requires the existing output's provenance marker to **match** the source — the encoder never read one there, the decoder only checked that one existed. The dry-run preview runs the same check. See [upgrading.md](../upgrading.md#v250---delete-skipped-needs-a-matching-provenance-marker-in-every-mode) for archives without markers.

### Changed

- **Delete confirmation only when something can be deleted** (encoder, decoder): a scheduled re-run of an archived folder used to wait for a token on a closed stdin and exit 3 forever.
- **In-place recompression of multi-page documents** (mode 8): a group's pages are replaced together once the last one is verified, or none of them; single files are still replaced as they finish. Overwriting an output whose markers name another origin (modes 1/3) is logged loudly.
- **Settings are read, never copied**: the wrapper always passes its export marker and reads each script's own output-folder names; every script starts each run from the settings at the top of its file (an in-process second run no longer inherits the first one's `--delete-source`).
- **Decoder**: if djxl does not report the ICC probes, a lossy ICC-blob file is refused instead of decoded with wrong colours.
- **Transcoder**: `--force-convert -d 0` JPEG archives record their checksums (a later delete run can prove them); `--dry-run` starts no subprocess; `--to-srgb`/`--icc-profile` on a JPEG → JXL encode warn that they do not apply.
- **Wrapper**: a hand-edited session with an unknown format, a dead `ExportMarker`/`ExportJxlFolder` cell on a mode without them, a rename on the lossless JPEG recovery and invalid resize answers are refused up front; a child interrupted with Ctrl+C stops the manifest; the end-of-run summary counts entries that never started.

Every fix has a regression test proven to fail against the pre-fix code, and the suite no longer depends on test order. The release was also run against real files — 16-bit ProPhoto exports, a 3-page RGB+IR film scan and JPEGs: captions carried verbatim, foreign and markerless archives kept, multi-page split → reconstruct bit-identical, in-place group replacement and veto, JPEG ↔ JXL bit-exact. Full list: [bug tracking](bug_tracking_since_v1.0.md) (round 43, #439–#469). **1921 tests.**

---

## v2.4.0

**Released 2026-09-27, superseded by v2.5.0.** Manifests gain per-row export control.

### New: per-row export columns in manifests

Three optional columns after `Direction` let one row carry its own export settings, on top of the run's:

```csv
Source,Destination,Mode,Direction,ExportMarker,ExportSubfolder,ExportJxlFolder
G:\fotos\_EXPORT\A,,6,tiff2jxl,,,PRINT_JXL
G:\fotos\_EXPORT\B,,6,tiff2jxl,,,SCREEN_JXL
G:\fotos\_EXPORT,,7,tiff2jxl,,TIFF16,
```

- **`ExportMarker`** (all six directions) — detect and scan that row under another export marker instead of the run's.
- **`ExportSubfolder`** (all six, only mode 7 uses it) — pass `--export-subfolder` for that row. Filled on a row whose `Mode` cell is present and not 7, the manifest is refused with the row named; a row without a `Mode` cell (legacy) is still accepted.
- **`ExportJxlFolder`** (`tiff2jxl`/`jxl2jxl` only) — name the modes 6/7 output folder for that row; a value in any other direction refuses the manifest.
- **An empty cell keeps the run's value** (wizard, preset or config) — unlike the five derivative columns, where empty means "not applied" — so filling one row never resets the others.

The generator writes the three columns (empty) whenever the manifest has a mode-6/7 row — `ExportJxlFolder` only in the two directions whose child accepts the flag. A mode-7 row whose Source sits above the marker now warns with the fix (fill `ExportSubfolder` on that row), and unattended presets stay refused.

### Changed: the collision skip-check reads each row's marker

The check that decides whether the expensive full output scan can be skipped now uses the marker each row actually runs with. Disjoint trees under different markers still skip the scan; two marker folders that nest (`_EXPORT` in one row, `_EXPORT/SITE` in another) force it — the exact-marker comparison could not see the nesting, and both children write their output folders into the shared tree.

Every change has a regression test proven to fail against the pre-fix code. The per-row paths were also verified end to end against real 16-bit TIFFs through the real wrapper and children: each row wrote only its own output folder, the mode-7 subfolder filter excluded the sibling subfolder, no JXL landed anywhere else, and a same-named collision in one shared output folder was refused before any child started. **1752 tests** in the suite.

## v2.3.0

**Released 2026-09-26, superseded by v2.4.0.** Derivatives at any size, and a colour fix for JXLs whose ICC profile has a table tone curve. The delivery JPEG for the web or for print can now come straight from the ProPhoto master, resized and sharpened like a Capture One export.

### New: resize + output sharpening

`--resize-long PX`, `--resize-short PX` or `--resize-percent P`, and `--sharpen none|screen|print`, on two scripts:

- **jxl_jpeg_transcoder.py**, JXL → JPEG/PNG: a delivery file at any size from the master (`--resize-long 2048 --sharpen screen --quality 92`);
- **jxl_recompressor.py**, JXL → JXL: `--output-icc`, resize and sharpen make the run a derivative, and the recipes combine.

Aspect ratio is always kept, and nothing is enlarged without `--allow-upscale`. Sharpening works on the Lab **L** channel only (no colour fringes). The presets are fitted to Capture One's defaults on real Nikon Z7 exports at 1000–3000 px and full size: `print` is within 0.1 dB of the per-size best everywhere. A resized/sharpened file is a **derivative** with every guarantee `--output-icc` has: never in place, never deletes, never overwrites a non-derivative, and it carries `jxlphoto-derived:<recipe>` instead of the provenance markers, so changing the recipe re-derives on the next sync.

### New: per-row options in manifests

`jxl2jxl`, `jxl2jpeg` and `jxl2png` manifests carry five optional columns after `Direction`: `OutputICC, Resize, Sharpen, RenameFrom, RenameTo`. A filled cell overrides the wizard's answer for that row only, and an empty cell means "not applied". The generated CSV already has them (empty), and older manifests load unchanged. An invalid value refuses the whole manifest before anything runs, the confirmation screen shows each row's recipe, and the derivative rules (never in place, never deleting) are checked per row.

### New: `--icc-profile AdobeRGB` in the transcoder

The same built-in Adobe RGB (1998)-compatible profile as the recompressor. Built-in names are now case-insensitive, and a missing `.icc` path is refused up front.

### Fixed: table-curve ICC profiles decoded with wrong colours (#437, #438)

A profile whose tone curve is a **table** has no native JPEG XL form, so a lossy cjxl stores the whole ICC and djxl returns the pixels in **linear sRGB**. The decoder pasted the original ICC on them (15.4 dB, colours completely off, logged as OK), and the derivative paths did the same. Now the case is detected from djxl itself, and the pixels are decoded to 32-bit float — which keeps the colours outside sRGB that an integer PNG would clip — and **converted** to the original profile: **51.9 dB**, the same as a native-profile file. Grey masters are covered too. The encoder's cautious test now refuses to embed such a profile in a lossy JXL. The plain explanation: [why the fix goes through a float decode](../jxl_color_internals.md#why-the-fix-goes-through-a-float-decode-the-plain-version).

### Also fixed

- **#436:** a colour conversion of an **sRGB-encoded** JXL (`--to-srgb`/`--icc-profile`) re-tagged the pixels instead of converting them. The transcoder now always assigns the source profile explicitly.

Every fix has a regression test proven to fail against the pre-fix code. **1710 tests** in the suite. Full detail in [bug tracking](bug_tracking_since_v1.0.md) (rounds 41–42) and [new features](new_features_since_v1.0.md).

---

## v2.2.0

**Released 2026-09-24, superseded by v2.3.0.** The stable release of the v2.1.1 beta line, plus a new use for the recompressor: light 16-bit colour-converted copies of the masters. Four audits of the v2.1 series (rounds 37–40, 88 fixes), almost all in the delete/provenance/dry-run safety layer. Existing command lines keep working, but some TIFFs that earlier releases archived wrongly are now refused.

- **Colour-converted derivatives (`--output-icc`).** The recompressor makes the light delivery set (e.g. a d=1.0 sRGB copy in `_EXPORT/16B_JXL_sRGB`) straight from the ProPhoto masters: decoded at 16 bits and converted with ImageMagick from the master's own ICC (relative colorimetric + black point compensation). Disposable by construction — never in place, never with `--delete-source`, never overwrites a non-derivative even with `--overwrite`, re-derived when the target changes — and stripped of the `jxlphoto-src`/`srcsum` markers, so a derivative can never pass as an archive. Measured: a d=1.0 sRGB derivative from a d=0.05 master lands 0.017 dB from a direct TIFF encode, at the same size.
- **`--rename-from/--rename-to`** (recompressor) swap the profile token in output names at planning time, so sync and the duplicate-output abort see the final name; **`--export-jxl-folder NAME`** (encoder + recompressor) chooses the modes 6/7 output folder per run or preset. All three are in the wrapper (Step 5/6 questions, presets, manifests).
- **The lossy distance floor follows the installed cjxl.** The "floor at 0.05" is libjxl 0.12 behaviour ([PR #4238](https://github.com/libjxl/libjxl/pull/4238), Level 5); 0.11 only clamps below 0.01, where d=0.01 measured 60.4 dB PSNR against 51.7 dB at d=0.05. The floor is now read from `cjxl --version` — 0.05 on libjxl 0.12+, 0.01 before — fixing a false dead-zone warning and a recompressor copy-instead-of-shrink on 0.11.
- **⚠️ Four things from earlier releases to check** (v2.2.0 refuses or keeps in each, but cannot repair what an earlier run already did): TIFFs in CIELAB/YCbCr/MINISWHITE photometric were archived as RGB/MINISBLACK (wrong colours or inverted tones) and are now refused; `jxl_tiff_decoder.py --matrix --delete-source` dropped the alpha channel and deleted the JXL anyway (sources now always kept under `--matrix`); `jxl_jpeg_transcoder.py --force-convert --distance 0 --delete-source` broke the JPEG reconstruction data and deleted the JPEG untested (the full reconstruction proof now runs; `--repair-jbrd` audits and repairs); `jxl_recompressor.py --delete-source --delete-skipped` in modes 1/3 could delete on a same-named output from a different photo (the provenance proof is now required in every mode).
- **Rounds 37–40 (bugs #347–#434):** sources deleted without proof (a foreign master TIFF admitted to the decoder's `--delete-skipped`, a multi-page marker-read failure zeroing the group veto, a keep-smaller copy skipping the MD5 proof, a decode promoted before its verdict); dry runs that lied (every preview now uses the same predicates as the real run); killed runs that poisoned sync (outputs are written to a temp beside the final name and swapped in atomically after the integrity check; `checksums.md5` appends locked across manifest children; wrapper config saved atomically). Also: `--repair-jbrd` strips every marker pair, JPEGs with trailers over 64 KiB (Motion Photos) pass the gate, manifests resolve relative paths against the CSV's folder instead of System32 under Task Scheduler, the wrapper keeps the recompressor policies, the lineage `gen=` never counts down, log names carry the pid.

Every fix has a regression test proven to fail against the pre-fix code — **1576 tests** in the suite, including real-codec runs against real Capture One exports and film scans.

---

## v2.1.1_beta1

**Released 2026-09-20 as a pre-release, superseded by v2.2.0** (which ships all of it). Maintenance beta on top of v2.1.0 — ten fixes from the second audit of the recompressor release (round 37, bugs #347–#356), all in the safety/reporting layer. No command line and no file format changes.

- **Dry runs no longer lie.** The decoder and recompressor skipped the provenance refusal gate in dry runs — the simulation promised outputs the real run refuses, with `errors: 0` in the summary. Both now preview the refusals (`DRY | would REFUSE`, counted as predicted errors), and the recompressor dry run exits 0.
- **Outputs are never written under their final name.** A run killed externally used to leave a truncated file at the final path with a fresh mtime — which the next smart-sync run then treated as up to date forever. All four scripts now write a uuid temp beside the final and swap it in with an atomic same-folder `os.replace` only after the integrity check.
- **`checksums.md5` appends are serialized across processes.** Two manifest entries targeting one folder are two child processes; the thread lock only serialized one, and appends interleaved mid-line. A sibling `.lock` file (fail-closed: an untaken lock skips the line, never a torn write).
- **Wrapper: recompressor policies survive the wizard.** Step 6A rebuilt the advanced options from scratch and dropped `on_downgrade`/`on_regeneration`/`on_unknown`/`jbrd_policy`/`no_keep_smaller` (the child fell back to `ask` — a silent skip on the wrapper's pipe); the manifest builder never emitted `--on-unknown`/`--jbrd-policy` at all. The wizard now asks both on the recompressor path and carries the rest through every branch.
- **Encoder: `--encode-tag xmp` merges the EXIF Software chain.** A TIFF recovered from a `--encode-tag software` JXL carries the lineage chain in EXIF Software; the xmp branch left it there beside the new dc:Description record, and the recompressor trusted the stale one. Both fields are now merged into dc:Description and the machine block is stripped from Software (unrelated text kept).
- **Recompressor: keep-smaller fallback passes the MD5 gate.** The verbatim-copy proof keyed on `action == "copy"`, but the keep-smaller fallback reports status `"copied"` with action still `"convert"` — a corrupt copy certified the deletion of its source.
- Smaller: log filenames carry the pid (two runs in the same second shared one log); the decoder counts a missing final output as a KEEP instead of leaving the gate silently; jbrd repair temps no longer wear a `.jxl` name (a crash left a fake input for the next scan) and honor `TEMP_DIR`; `--repair-jbrd` no longer requires cjxl (repair only needs djxl ≥ 0.12 + exiftool); the wrapper's mode-6 collision mirror matches the real finder's decoder-output skip.

Every fix has a regression test proven to fail against the pre-fix code (`tests/test_audit_round37.py`, 23 tests). **1357 tests** in the suite.

---

## v2.1.0

**Released 2026-09-20, superseded by v2.2.0 (v2.1.1_beta1 was a pre-release in between) and kept here for reference.** A new script joins the toolkit: **`jxl_recompressor.py`** — and a new destination in the wrapper ("JXL (smaller)"). No existing command line changes; nothing about TIFF/JPEG conversion moved.

### Why

Archives were written at `d=0.05–0.1` when disk was cheap. When storage runs short, the right move is a **single** generation of lossy re-encode to `d=1.0–2.0` — not several, and never blind. The recompressor is the batch tool for that move.

### What it guarantees

- **Metadata survives.** cjxl carries nothing across a JXL→JXL re-encode, so the script copies EXIF/XMP/IPTC with exiftool, keeps the base64 ICC and every `jxlphoto-*` provenance marker verbatim, and restamps `cjxl d=/e=` with the **new** parameters (the old tag is replaced wherever it lived; unrelated text is kept).
- **Counterproductive requests are caught.** Each file's recorded parameters are compared against the request: same distance, or a *lower* distance than an already-lossy source, cannot gain anything. The default policy asks once per batch (unattended runs fail closed to *skip*); `copy`/`skip`/`convert` are selectable per policy (`--on-downgrade`, `--on-unknown`).
- **JPEG-recoverable JXLs (jbrd) are copied verbatim by default** — recompressing would destroy the bit-exact JPEG recovery and the MD5 binding the transcoder's delete gates rely on.
- **Keep-smaller net.** A re-encode that comes out not-smaller than the source is replaced by the original bytes (in place: the original is simply kept).
- **Same delete machinery as v2.0.x**: `--delete-source`, `--delete-skipped`, `--verify-roundtrip`, provenance checks, three confirmations — and in the wrapper, the same execution-time token gate.

### Generation counter in the encode record

The encode record is now an append-only lineage chain with a generation counter: `gen=N | cjxl d=X e=Y | cjxl d=... e=...` (any user caption stays first — the field is visible in Windows Properties). Every encode or recompression **appends** one entry (the recompressor used to *replace* the record, erasing the history), and `gen=N` counts the **lossy** (`d>0`) entries — reconciled from the chain on every write via `max(stored, count)`, never incremented, so a hand-edited field self-corrects on the next pass. The encoder also no longer deduplicates: re-encoding a decoder-produced TIFF at identical d/e appends a second entry, because decode-then-re-encode is exactly where a generation of loss happens.

Why it matters: controlled chain tests showed that at a fixed byte budget each extra lossy generation costs ~0.2–0.6 dB of PSNR on top of what the byte reduction alone costs — and the marginal cost grows with the number of generations — while the recorded nominal `d` stops describing the result: a 19-generation chain landed 9 dB below a single direct encode at the same file size (nominal d≈1.5, perceptual quality of d≈4–7). The **`--on-regeneration`** policy (`ask`/`copy`/`skip`/`convert`, default `ask`, unattended = skip) fires when a file has **already been lossy-recompressed at least once** (`gen >= 2`) and the request adds another — closing the hole where a slow drip of `d=0.1 → 1.0 → 1.5 → 2.0` runs years apart passed every per-step check. The threshold is 2, not 1, because every lossy file this toolkit's encoder produces is born at `gen=1`: guarding at 1 turned the recompressor's main use case (encoder previews → final archive) into an `ask` that silently skipped everything headless. It sits beside `--on-downgrade`/`--on-unknown`, unchanged, and when two policies fire the more conservative action wins. The wrapper asks the question up front, like the other policies.

### ⚠️ `--encode-tag off` now strips the record (encoder)

The encoder's `off` previously only *omitted* the record — but a TIFF produced by the decoder carries the JXL's `dc:Description` along, so the stale `cjxl d=/e=` chain survived into a file it did not describe, and the recompressor would trust it. Now `off` matches the recompressor: it records nothing **and** strips any `gen=`/`cjxl` record from the copied Description/Software (unrelated text is kept). It remains the only way to deliberately discard the lineage. If you relied on `off` carrying old metadata through, that no longer happens.

Legacy archives need no migration: a chain with no `gen=` reads as `gen =` (lossy entry count), exactly what it always meant.

### New: `--modular on|off` (encoder) — measured: not for photos

The lossy encoder is now selectable: `--modular on` forces the Modular encoder for lossy output (default off — cjxl's VarDCT decides). We measured before shipping: 7 real masters (Nikon Zf/Z8 ProPhoto 16-bit TIFFs, medium-format film scan, IR dust-channel scan, negative scan), SSIMULACRA2 at d=0.05/0.10 — quality is a wash (every margin ≤ 0.39), VarDCT smaller in 14/14 files (modular up to +33%) and 20–100× faster. So the flag exists for what Modular was built for (screenshots/graphics batches), the wrapper only asks inside Step 6A (advanced options), the default behavior is untouched, and the disk-space preflight estimate now matches the chosen encoder.

### New: decode-side remedies for the jbrd marker damage

A failed `djxl --reconstruct_jpeg` on the JXL→JPEG path now names both remedies instead of a bare djxl error. **`--auto-repair-jbrd`** repairs a copy in the system temp and decodes from it — the JXL is never modified, and the delete gate never deletes that source in the same run (the recovered JPEG has identical image data but re-serialized XMP bytes). In the wrapper: the auto-repair is a Step 6A question on JXL→JPEG, and `--repair-jbrd` is **main menu option 8** (audit by default).

Verified against real files, end to end: Capture One ProPhoto 16-bit exports and film scans (including RGB+IR scans where the IR channel is its own grayscale page) encoded to `d=0.1`, recompressed to `d=1.0` (archive 264 MB → 44 MB), every marker (multi-page group, grayscale, provenance, ICC) carried over verbatim, the recompressed archive decoded back to multi-page TIFFs with page structure, dtype, photometric and ICC placement identical to the originals (33–53 dB PSNR, no brightness shift), and `--delete-source --verify-roundtrip` deleting only after per-file pixel verification passed. **1334 tests** in the suite.

---

## v2.0.3

**Released 2026-08-23.** Bug fixes only. No command line and no file format changes: v2.0.2 commands keep working exactly as written. Three audit rounds (32–34) across all four scripts, verified against the real fixtures — the 16-bit Capture One exports and the RGB+IR film scans — not just the mocked suite.

### The JXL → JPEG delete gates trusted the JXL's name

`checksums.md5` holds the original JPEG's hash keyed by the JXL's **filename**. A delete-skipped run compared that stored hash against the recovered JPEG on disk — and the JXL being deleted never entered the comparison. Replace `photo.jxl` with a different, same-named JXL (a re-export, a restore mix-up) and the old archive still matched, so the replacement was deleted having never been archived. This was documented as "provenance PROVEN"; it was proven for the name, not the bytes.

The gates now bind the file's **content**. The encoder stores the JXL's own MD5 beside the original's (a `<name>.jxl-md5` companion line; old databases keep working), and a delete run compares it against the JXL in front of it. Archives written before this release fall back to a real `djxl --reconstruct_jpeg` comparison. When neither proof can run, the source is kept. Verified end to end with the real tools: a swapped JXL is kept with a message saying exactly why, on both the new and the legacy path.

### An RGB ICC was attached to grayscale output

On the `--to-srgb` / `--icc-profile` paths (transcoder and decoder), grayscale output received the **RGB** profile — which PNG rejects as a mismatched `iCCP` and which is equally wrong on a 1-component JPEG. Every film-scan IR page took this path. Grayscale images now keep their pixels and skip the profile. *(Round 32.)*

### The rest

- **The wrapper's manifest collision scan compares its two entry families against each other again.** A round-31 performance change bucketed entries into two families and only compared within each — a mode-6 entry and an in-place entry aimed at the marker's output folder could race on the same outputs from two child processes. Cross-family containment now forces the full scan; disjoint libraries keep the fast path.
- **A failed move out of staging no longer deletes a good pre-existing destination.** The cleanup assumed "staging copy survived ⇒ destination is partial", which is wrong when the move failed before writing (a locked or read-only destination) or after the copy but before the unlink (a complete copy). The destination's identity is snapshotted before the move; only a provably-written, provably-incomplete result is removed. All three backends, kept identical by the parity test.
- **Re-encoding a lost page of a pre-v2.0.2 multi-page archive heals it again.** v2.0.2's group-id change made the id cover the page set, so the re-encoded page landed in a different group than its surviving siblings — the decoder saw two truncated groups and sent the user hunting for a page that is not missing. The encoder now adopts the siblings' legacy id when they prove it (unanimous, matching the old formula, all within the planned page set), and the decoder recognizes the mixed-version shape and advises a full re-encode instead.
- **The decoder treats a failed metadata copy as an error that blocks the delete.** exiftool's exit code was never checked: a failed copy silently dropped the metadata, the pixel-valid TIFF passed the integrity gate, and `--delete-source` removed the JXL — the only remaining copy of that metadata.
- **The decoder's multi-page marker reader normalizes path case**, like its sibling already did; an exiftool reply with a differently-cased drive letter silently dropped the group markers, and a delete run then peeled a split apart page by page.
- **The `--delete-source is ARMED` dry-run notice now prints in all three transcoder entry points** — v2.0.1's changelog claimed it did; only one of the three had it.
- Plus a per-script batch of lows: the wrapper charges the delete token only after checking the child script exists, `--list-presets` works without codecs, Ctrl+C cancels cleanly (exit 130, summary still printed), hand-written mode-7 manifests get their `--export-subfolder`, corrupt session files are refused field by field; the encoder counts skipped files in the real-run summary, validates `TEMP2_DIR`, classifies zero-page TIFFs as corrupt in every multipage mode, and no longer lets mode 6 honor the mode-7 subfolder exemption; the transcoder asks for the requested bit depth on the ICC paths and stops charging the lossy token for PNG → JXL at `--distance 0`.

**1129 tests**, up from 1027 — every fix-targeted test verified failing against the pre-fix code. Round trips re-verified on the real fixtures: TIFF → JXL → TIFF pixel-identical (16-bit ProPhoto exports; the RGB+IR scan, thumbnail excluded, IR page grayscale), JPEG ↔ JXL MD5-exact, and the swapped-JXL scenario above run end to end. Full detail in [bug tracking](bug_tracking_since_v1.0.md) (rounds 32–34).

---

## v2.0.2

**Released 2026-08-19, superseded by v2.0.3 and kept here for reference.** Bug fixes only. No command line and no file format changes, and JXLs from earlier versions are read the same way.

Converting a file has been clean in every audit round. This one looked at converting it a **second** time, and that was not.

### Re-archiving a scan merged a page from the previous round

A film scan is `[image, thumbnail, IR]`, and `--thumbnail-mode exclude` leaves the real pages on their original indices — so the archive is pages `{0, 2}`: `scan.jxl` and `scan_page2.jxl`. Decode that and the TIFF has two pages, `[image, IR]`. Encode it again in the same folder and the IR page is index 1, so you get `scan.jxl` and `scan_page1.jxl` while `scan_page2.jxl` from the first round stays where it was.

The multi-page group id was a hash of the source *path*, identical both times, so all three files claimed the same group and the decoder wrote them into one TIFF with the IR page twice — a structurally valid file, reported as `0 errors`.

Nothing was destroyed: the group was flagged as incomplete and `--delete-source` kept the sources. But the TIFF was wrong and the run called itself a success. Three changes close it — the group id now covers the pages a split produces, so a leftover cannot join a later one; the decoder refuses to merge a group holding more members than the split recorded, telling them apart by the source-bytes id each output carries and failing closed when it cannot; and the encoder names leftovers it finds in the destination. The second of those also repairs folders **already** in this state, where every member shares one id.

### The rest

- A manifest that deletes now asks the same three questions as the `[D]` menu: verify each output against its source, whether to cover originals already converted, and how an existing output is matched to the source replacing it. A manifest does not go through that menu, so it reached the deletion with the structural check alone.
- "Incomplete group" gave one message and one piece of advice for two opposite problems — pages missing and pages extra.
- Mode-6 manifests no longer walk every library before starting. Entries writing inside their own Source cannot collide when the Sources are disjoint, so `G:\2024` / `G:\2025` / `G:\2026` begins converting immediately. Sources are now checked for overlap rather than assumed disjoint.
- `Added JPEG preview ... with ICC` was logged with no ICC attached — every film-scan IR page, where the profile is inherited and deliberately not written.
- `CreatorTool` went into an exiftool argfile unsanitised in the transcoder, which had no `_argfile_safe` at all.
- One of two readers split a single-value `dc:Relation` on commas, enough to tear `Smith, John` in half.
- A JXL → JPEG preset showed a `d=` it never uses, left over from an earlier TIFF run.
- The cautious ICC test held its lock across the probe, stopping every worker the first time a profile appeared.
- The `output` positional was documented "mode 0 only"; mode 2 takes it too.

**1017 tests**, up from 994 — eighteen of the twenty new ones verified failing against the pre-fix code. Full detail in [bug tracking](bug_tracking_since_v1.0.md) (round 31).

---

## v2.0.1

**Released 2026-08-13, superseded by v2.0.2 and kept here for reference.** A maintenance release on top of v2.0.0. Nothing here changes a command line or a file format: v2.0.0 commands keep working exactly as written.

v2.0.0 shipped a lot of new machinery around the moment a file is deleted, so this round audited it the way the [AGENTS notes](https://github.com/rsilvabr/jxl-photo/blob/main/AGENTS.md) ask for — against real photos rather than the synthetic test suite. The fixtures were 16-bit Capture One exports, a 260 MB Z8 export, and the 756 MB RGB+IR film scans (RGB page + embedded preview + IR `MASK` page, carrying a 217 KB scanner ICC).

**The conversion path came out clean, end to end.** Every lossless round trip was pixel-identical with the ICC, `SubfileType` and page structure intact — the IR `MASK` page included. JPEG ↔ JXL recovered byte-identical with MD5 PASS. Alpha, pure grayscale, 8-bit and CJK/accented paths all survived. The v2.0.0 gates held under real files too: the cross-run provenance refusal, the incomplete-split KEEP, staging + delete, and the scanner-ICC lossy workaround each did what the READMEs promise.

The six defects are all *around* that core:

- **The delete confirmation counted the wrong files in mode 7.** The wizard's "About to delete originals" panel applied the export marker but not the `--export-subfolder`, so it counted every subfolder under the marker for a run that converts one of them. With `_EXPORT` holding `16B_TIFF`/`AdobeRGB`/`sRGB` it announced 2 files (TIFF → JXL) or 3 (JXL → TIFF) for a run that touches 1 — and a *disjoint* set, not a superset. That count is the documented way a wrong folder is caught before the HHMM token is charged, in the mode the READMEs call the most common Capture One workflow. The run itself always converted the right files; only the preview lied.
- **A manifest run leaked its export marker into the rest of the menu session**, which made the count above depend on what had been run earlier. Both sites now share one helper so they cannot drift apart again.
- **`--multipage-mode split_all` reported `Thumbnail: exclude`** in the opening banner while encoding every thumbnail, two lines above its own log of a written `*_thumbnail.jxl`.
- **The decoder README still documented the `SubfileType=4` (MASK) downgrade** that v2.0.0 had already fixed — so someone reading it about their own film scans was told the IR page is demoted when it is not.
- **The dependency status bar was unreadable in a redirected log**: `✓` and `✗` both became `?`, so a scheduled-task log could not say which tool was missing.
- One comment in the integrity gate understated its cost by a whole page.

**994 tests**, up from 981. Ten of the thirteen new ones were verified failing against the pre-fix code; the other three are controls that must pass on both sides. Full detail in [bug tracking](bug_tracking_since_v1.0.md) (round 30).

---

## v2.0.0

**Released 2026-08-09, superseded by v2.0.1 and kept here for reference.** Everything below landed after v1.9.1, across seven internal audit rounds. Ordinary conversion is unchanged — same pixels, same ICC, same metadata, validated again on real Capture One exports and the 756 MB RGB+IR film scans. What changed is everything around the moment a file is **deleted**.

### Upgrading from v1.9.1

Two behaviour changes can affect a command line you already have. Both are in the destructive path; nothing else needs attention.

**1. `--delete-source` is honoured in every mode.** v1.9.1 had `if DELETE_SOURCE and mode == 8` in all three scripts — outside mode 8 the flag was accepted and ignored. If you have a saved command, preset, manifest or scheduled task using `--delete-source` with any other mode, it deleted nothing before and deletes the originals now.

*What to do:* re-read any stored command that carries `--delete-source`. If the intent was "keep both", drop the flag. If the intent was archival, it now works as written — try it on one folder with `--dry-run` first, which reports exactly which sources would go.

**2. Outputs written before v2.0.0 can be refused.** In the folder-collapsing modes — 2, 4, 5, 6, 7, and now mode 0 when given an output folder — two sources in different folders can resolve to the same output. A run that overwrites an existing output *and* deletes the source that produced it would destroy the earlier photo, whose own original is already gone. So every conversion now records which source made it, and a delete run refuses an output it cannot tie to the source in front of it. An archive built before this release carries no such record.

*What to do, by direction:*

| Direction | Migration |
|---|---|
| TIFF → JXL | `--provenance adopt` once. Each unrecorded output is decoded, compared against its source, and stamped — a one-time healing pass, after which the strict check applies again. `--no-adopt-scan` skips the verification if you would rather trust the pairing. |
| JXL → TIFF, JPEG ↔ JXL | No adopt yet. Use a structure-preserving mode (0/1/3/8) for those folders, where nothing can collide and nothing is refused. |

**Also worth knowing if you script the tools:** a provenance refusal is a failure — it counts into the error total and exits `1`, where a refused run used to exit `0`. And outputs now carry `jxlphoto-*` markers in `XMP-dc:Relation`; they are stripped from anything this toolkit reconstructs, so a round trip is unaffected.

### Archive and replace

- **`--delete-source` works in every mode (0–8)**, in all three scripts. Convert into a separate tree and drop the originals — the workflow that was previously impossible without doing the move yourself.
- A source is deleted only when: every page of it converted **this run**; no page was dropped by the multi-page policy; the output exists at its **final** path (and if staging was used, the move there actually succeeded — a stale file already sitting there does not count); it passes the integrity check **there**; and, with `--verify-roundtrip`, it decodes back to the source pixels.
- **`--verify-roundtrip`** *(TIFF → JXL)* — the only gate that looks at pixels rather than at file structure. At `--distance 0` the decode must be identical; on a lossy run it is a brightness + PSNR sanity check that catches a black or scrambled encode. Opt-in: it costs one full decode per output.
- **`--delete-skipped`** — also delete sources whose output already exists, so an archive interrupted between the conversion and the unlink can be finished without re-encoding the library. Never acts on the timestamp: the output must exist and pass its checks.
- **Three gates before anything goes**, each more specific than the last: a plain y/N, then the concrete consequence (how many files, from which folder, to where), then a time token that cannot be answered by reflex. A dry run never charges the token.

### Provenance

- Every conversion records **which source produced it** — `jxlphoto-src` (the location) and `jxlphoto-srcsum` (the bytes), in the XMP `dc:Relation` bag.
- `--provenance path` (default, free) compares the recorded location · `content` also accepts matching source bytes, so it survives folders you moved · `adopt` (**TIFF → JXL only**) verifies and stamps an archive built before the markers existed.
- A mismatch always fails closed: not converted, nothing overwritten, nothing deleted. `adopt` relaxes "I cannot tell", never "I can tell it is wrong".
- The check also covers **mode 0 with an output folder**, which flattens every source into that folder exactly like mode 2.

### Multi-page and film scans

- A split now records **how many JXLs it produced** (`jxlphoto-pages`). A group that arrives with pages missing is reported and its sources kept — the short TIFF it produces is a perfectly valid file, so no integrity check, round trip or checksum downstream could tell it was incomplete.
- `--allow-incomplete-groups` deletes anyway, for a page that is genuinely lost.
- A gap in the page numbers is **not** treated as a missing page: `--thumbnail-mode exclude` drops the thumbnail and leaves the real pages on their original indices, so the ordinary `[real, thumb, real]` scan archives completely as pages `{0, 2}`.
- Scanner IR pages keep their role — `SubfileType=4` was being downgraded to 2 on decode.

### Robustness

- **A failed move out of staging no longer leaves a truncated file** at the destination with a fresh timestamp, which smart-sync would then skip forever. A destination volume that is full stops the run instead of producing one failure line per remaining file.
- **`--dry-run` touches nothing.** It no longer creates the staging or temp folders while validating them, and no longer stamped provenance markers into real files.
- **Refusals reach the exit code and the summary** in all three scripts and all their commands — an auto-mode run that refused every file used to exit 0 with an empty failure list.
- **A rejected command line says so**: the wrapper tells a usage error apart from a safety abort instead of reporting both as "aborted by a safety check".
- A manifest stops when a child aborts, `--clean-staging` never sweeps during a dry run, and messages emitted before the logger was configured now reach the log.
- Flags that do nothing in the given combination say so instead of looking effective.

### Under the hood

- 121 new regression tests (830 → 973), every one verified failing against the code before its fix.
- A parity test pins the helpers the four scripts deliberately duplicated, so a fix applied to one copy cannot silently miss the others.

---

## v1.9.1

**Released 2026-08-02, superseded by v2.0.0 and kept here for reference.** This is the release where the tool stops flying blind: a run now measures how much space it will need before it starts, stops cleanly instead of grinding when a disk fills, says something during a slow folder scan instead of looking frozen, and reports what it left behind in staging.

v1.9.1 itself is a small fix on top of v1.9.0: **manifest runs no longer stall silently before starting.** The cross-entry collision guard skips its full recursive scan for the per-source output modes (0/1/3/6/7/8), where every entry writes inside its own Source tree and a cross-entry collision is impossible — mode 6/7 manifests over large libraries now start immediately. When the scan does run (modes 2/4/5, where entries can share an output folder), each entry prints `Collision check: scanning <folder> ...` so the wait is visible. No changes to conversion logic; safe update for everyone.

> **Behaviour change in v1.9.0 — read this if you script the tools.** A run that fills its output volume now **aborts and exits 2** instead of failing every remaining file and exiting 1. Automation that treats "non-zero" as one bucket is unaffected; automation that distinguishes `1` (some files failed) from `2` (aborted) will now see `2` for a full disk — which is the retryable case.

Highlights (v1.9.0):

- **Space estimate before the run starts** *(TIFF → JXL only)* — `jxl_tiff_encoder.py` encodes three crops of your own files to measure this batch, then warns if the output will not fit staging or destination. Warns only, never blocks. `--no-preflight` skips it.
- **A full disk stops the run** — instead of failing every remaining file one by one. Queued files are reported as *not attempted*, and the run exits `2`.
- **Slow folder scans show progress** — a 25-second walk on an external drive no longer looks frozen. Fast local scans stay silent.
- **Staging leftovers are reported** — and `--clean-staging` sweeps the old ones.
- **Distances below 0.05 do nothing** — cjxl clamps them; `0.02` and `0.05` give byte-identical files. Use `--distance 0` for real lossless.
- **Three delete-gate bypasses closed** — `--delete-source` in the wrapper's expert-flags field could delete originals unattended.
- **Corrupt saved workflows are refused** — a hand-edited config no longer ends the run in a traceback.
- **Manifest entries with `..` refuse the whole file** — they used to be skipped while the run carried on.

Full release notes: [v1.9.1](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.9.1) · [v1.9.0](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.9.0) · [v1.8.4](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.8.4)

---

## v1.8.4

**Released 2026-07-28, superseded by v2.0.0 and kept here for reference.** Adds `--run-preset NAME`, which runs a saved preset without the menu and exits, so a recurring sync can live in Task Scheduler or cron. Sync is the default (`--overwrite` to redo everything) and `--dry-run` is never inherited from the stored run; presets that delete sources are refused unattended. `--list-presets` shows what is saved. Everything below came with v1.8.3 and is unchanged.

> **Breaking change (inherited from v1.8.0):** in `jxl_jpeg_transcoder.py`, modes **4 and 5 were swapped** — **4 = folder rename**, **5 = sibling folder**. Swap them in saved commands and manifests.

Highlights:

- **Your own distance in the menu** — entry `[2]` of Step 2 now shows the distance you set in option 4 (e.g. `d=0.05 — Your default`), instead of forcing a trip through `[4] Custom` on every single run. Ships as `0.1`, so nothing changes until you set it. `[4] Custom` comes pre-filled with the last value you used.
- **Manifest runs are repeatable** — `Repeat last workflow` now handles them: it re-reads the CSV (so edits you made in Excel count), skips the pointless input-folder question and goes straight to overwrite/sync and dry-run. Keeping a library in sync is two keystrokes; it used to mean walking through the whole wizard again.
- **Presets (option 7)** — save the last workflow under a name and run it later. Several recurring jobs (a nightly manifest sync, a per-shoot conversion) can coexist instead of overwriting one another in the single "last workflow" slot.
- **Settings that actually apply** — changing workers/quality/effort/distance in option 4 now also drives the next run, repeats included. They used to write a separate value that no run ever read, so editing them appeared to do nothing.
- **Manifest runs end with a real summary** — a per-folder table, a file-level TOTAL across every entry, and the **paths** of the files that failed. A multi-hour run over three folders used to end with `3 OK` (counting folders), the per-folder numbers already scrolled away into three separate logs. Also saved to `Logs/jxl_photo/<timestamp>.log`.
- **Corrupt files no longer hide in the `skipped` count** — a TIFF with no readable pages was reported as "skipped by multipage policy", a policy that never asked for it. It now has its own count and its own section. Exit codes are unchanged: a damaged input is not a failed run.
- **No silent data loss** — 16-bit decode failures, a "repaired" corrupt JXL, and weak delete verification now all fail loudly instead of quietly proceeding.
- **Multi-page TIFFs are safe by default** — every page is kept (`--multipage-mode split`) instead of just page 0, and mode 8 refuses to delete a source whose pages were dropped.
- **Every output is verified before being trusted** — a corrupt or partial JXL/JPEG/PNG/TIFF is caught and cleaned up instead of reported OK.
- **Manifests are Excel-safe and collision-checked** — UTF-8 BOM for non-ASCII paths, cross-entry output collisions refused up front.
- **Better throughput on large libraries** — the thread pool no longer stalls at folder boundaries.

Full release notes: [v1.8.4](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.8.4) · [v1.8.3](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.8.3) · [v1.8.2](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.8.2)

---

## What's New in v1.7

### Multi-Page TIFF Support
TIFFs with more than one page are now handled explicitly instead of silently discarding extra pages.

**TIFF → JXL encoder:**
- `--multipage-mode ignore` — encode only page 0 (original behavior, default)
- `--multipage-mode skip` — skip files that have more than one "real" page
- `--multipage-mode split` — encode each real page to a separate JXL (`photo.jxl`, `photo_page2.jxl`, ...)
- `--multipage-mode split_all` — encode every page, including thumbnails

Thumbnails are detected via standard TIFF `SubfileType` flags (`is_reduced` / `is_subifd`). When splitting, thumbnails can be excluded or included with a configurable suffix (`_thumbnail` by default).

**JXL → TIFF decoder:**
- Reconstructs multi-page TIFFs from pages that carry the encoder's XMP group marker (`jxlphoto-mpg:` in `XMP-dc:Relation`). Grouping is marker-based, not name-based, so independently-named files such as `scan.jxl` + `scan_page2.jxl` are never merged unless they were split by this encoder.
- Preserves per-page ICC profiles: each page is restored with its own ICC tag; pages that inherited ICC from IFD0 are reconstructed without an ICC tag, matching the original TIFF structure.
- Preserves grayscale pages and `SubfileType` role: single-channel pages are reconstructed as 2D grayscale, and inherited RGB ICC is not forced onto them. Non-standard `SubfileType` values (e.g. scanner IR/mask pages) are restored as `PAGE` semantics.
- Per-page bit depth policy: main pages stay 16-bit while 8-bit thumbnails are restored as 8-bit by default (`--depth-policy preserve_thumbnails`). Use `force16` for all 16-bit output or `preserve_original` to keep every page at its original bit depth.
- `--thumbnail-handling ignore` — ignore `_thumbnail.jxl` files
- `--thumbnail-handling include` — include thumbnails in the reconstructed TIFF (default)
- `--thumbnail-handling generate` — not yet implemented; falls back to `include`
- `--no-reconstruct-multipage` — disable multi-page reconstruction entirely

```bash
# Photos with main image + thumbnail → split JXLs
python jxl_tiff_encoder.py "E:\photos" "E:\photos_jxl" --mode 2 --multipage-mode split --thumbnail-mode include --distance 0

# Reconstruct the original multi-page TIFF
python jxl_tiff_decoder.py "E:\photos_jxl" "E:\photos_reconstructed" --mode 2 --thumbnail-handling include

# Film scanner workflow with IR/mask page (grayscale)
python jxl_tiff_encoder.py "E:\film_scans" "E:\film_scans_jxl" --mode 2 --multipage-mode split_all --thumbnail-mode include
python jxl_tiff_decoder.py "E:\film_scans_jxl" "E:\film_scans_tiff" --mode 2 --thumbnail-handling include
```

> **⚠️ IR channel / Digital ICE warning:** If your scanner software (e.g. SilverFast, VueScan) uses the IR page as a hidden channel for Digital ICE / dust & scratch removal, converting the TIFF to JXL and back may break that feature. Those programs often rely on vendor-specific tags and exact page ordering beyond the standard TIFF `SubfileType`. This tool preserves the page as a standard grayscale `PAGE`, but the original scanner software may no longer recognize it as an IR mask. Test with one file before batch-processing important film scans.

JPEG previews are automatically skipped when reconstructing multi-page TIFFs.

> **Scanner color profile note:** Scanner ICC profiles (e.g. SilverFast `SFprofT`) can cause `cjxl` to produce very dark images in lossy mode. The encoder works around this by not embedding the ICC in the intermediate PNG and restoring it into the reconstructed TIFF. The JXL file may therefore display with shifted colors in some viewers, but the TIFF round-trip is accurate. For scanner workflows, treat JXL as the backup container and the reconstructed TIFF as the final image.

### v1.7.1 / v1.7.2

- **Cautious ICC strategy (v1.7.1)** — the default `--icc-png-strategy cautious` round-trip-tests each unseen ICC profile through cjxl+djxl and caches the verdict, so scanner profiles that darken lossy encodes are skipped automatically.
- **Audit fixes (v1.7.1)** — a batch crash on JXLs without `jbrd` became a per-file error, lossy convert preserves EXIF/XMP/IPTC via exiftool, `.jfif`/`.jpe` support, `--multipage-mode skip` uses the detected real page.
- **v1.7.2** — the wrapper's `--delete-source` confirmation no longer gets stuck on the main wizard path, and lossy convert keeps Exif/XMP before the codestream after the metadata copy (IrfanView-compatible).

Full release notes: [v1.7.1](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.7.1) · [v1.7.2](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.7.2)

---

## What's New in v1.6

### Audit-Driven Fixes
This release fixes issues found during an independent audit of v1.5.3:

- **Encoder staging concurrency fixed** — failed outputs no longer get promoted when using multiple workers
- **Auto mode routing fixed** — JPEG folders are now encoded, not decoded; `--format jpeg` actually produces JPEGs
- **Manifest modes preserved** — generated manifests now include a `Mode` column, so modes 6 and 7 survive execution
- **Basic mode 16-bit fidelity** — PNG decode now preserves full 16-bit data
- **Matrix mode for libjxl v0.11.x** — uses the correct `--color_space` token
- **CMYK TIFFs rejected early** — no more silent RGBA mis-encoding
- **Wizard cleanup** — removed non-functional "skip" option; custom Target ICC asks for the real file path

### ICC Alias Cleanup
Only `sRGB` remains as a built-in ICC alias. `Adobe RGB` and `ProPhoto RGB` aliases were removed because Pillow cannot generate them on the fly; use actual `.icc` profile files instead.

---

## What's New in v1.5

### JXL → JPEG Auto-Detect Mode
**Smart per-file detection** for mixed JXL archives:
- Files **with jbrd box** → lossless transcoding (original JPEG recovered)
- Files **without jbrd** → lossy conversion with configurable quality
- Processes entire folders automatically, routing each file to the optimal method

### Optional JPEG Preview in TIFF Output
JXL → TIFF conversion now supports **disabling the embedded JPEG preview**:
```bash
python jxl_tiff_decoder.py folder/ --no-preview  # Smaller files, no preview
```
Default behavior unchanged (preview enabled for compatibility).

### Refined JXL → JPEG Options
Step 2 now offers three clear choices:
1. **JPEG Auto-Detect** — Recommended (auto-routes based on jbrd presence)
2. **JPEG Lossless** — Force lossless transcoding (requires jbrd)
3. **JPEG Lossy** — Force lossy conversion with quality/ICC control

---

## What's New in v1.3

### Auto Mode + Manifest System

> **Beta:** Auto Mode is functional but still being tested. If you encounter issues, use manual mode selection (options 0-8) which is fully stable.

**[A] Auto Mode** analyzes your folder structure and recommends the best organization mode automatically:
- Detects `_EXPORT`, `Export_Lightroom`, etc. (case-insensitive)
- Shows folder mapping preview before running
- Recommends mode with confidence level (high/medium/low)

**[P] Manifest CSV** — Generate, edit in Excel, then run:
```
[A] Auto Mode → [P] Generate manifest → Edit in Excel → [M] Run from manifest
```

- Edit paths, delete rows, reorder before running
- Comment out lines with `#` to skip temporarily
- Manifests saved in `manifests/` folder — rerun anytime
- Use with `--sync` to re-process only changed files

### Embedded JPEG Thumbnail in JXL (Optional)
Optional embedded 256px sRGB thumbnail in JXL files (removed in v2.12.0: no viewer tested in 2026-10 — Windows Explorer, XnView MP, IrfanView — reads it).
```bash
python jxl_tiff_encoder.py folder/ --embed-thumbnail
```
Adds ~20KB per file.

**Windows Explorer Note:** The current JXL WIC codec from Microsoft Store generates its own thumbnail and **ignores the embedded EXIF thumbnail**. Worse, it does so **without color management** — so if your image uses ProPhoto RGB or Adobe RGB, the thumbnail will show wrong/washed-out colors. This is a **Windows codec limitation, not a bug in this software**. XnView MP and IrfanView make their own thumbnails too (checked 2026-10).

**IrfanView Note:** EXIF display in JXL has limitations with this software:

| Source | JXL Type | EXIF in IrfanView | Why |
|--------|----------|-------------------|-----|
| **TIFF → JXL** | Lossless | ✅ Shows | Boxes reordered (Exif before codestream) |
| **JPEG → JXL** | Lossless | ❌ Hidden | Brotli compression (`brob` box) - IrfanView can't read |
| **JPEG → JXL** | Lossy | ❌ Hidden | Brotli compression (`brob` box) - IrfanView can't read |

For reliable EXIF viewing regardless of source, use **XnView MP** or **digiKam**.

**Wide-gamut Note:** On an Adobe RGB calibrated monitor, IrfanView and XnView MP may display wide-gamut JXL files (e.g. ProPhoto RGB) with a slightly muted appearance — comparable to the difference between an original Adobe RGB file and the same file properly converted to sRGB. The most vibrant colors that extend beyond sRGB may appear dulled. This is a **subtle viewer rendering limitation**, not data loss — the JXL file still holds the full gamut intact. If the image looks *heavily* desaturated, that is a real bug. You can verify preservation by decoding the JXL back to TIFF: the round-trip TIFF will show the original vibrant colors again in any color-managed editor. See [docs/jxl_color_internals.md](../jxl_color_internals.md) for details.

---

← [JXL Photo](../../README.md) · [All pages](../README.md) · [For developers](README.md)

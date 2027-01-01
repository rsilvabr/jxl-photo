# What jxl-photo does, case by case

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

*This page is about the menu and the scripts. Using the window? [Find by task](README.md#i-want-to) leads to its pages.*

Every function of the toolkit in one or two lines, with the page that explains it. Read the headings for your case and follow the links; [what it does not do](#what-it-does-not-do), at the end, says where it stops. To start: [the scripts, from the start](python.md) and [install.md](install.md).

The toolkit is four scripts and a menu that runs them: `jxl_tiff_encoder.py` (TIFF → JXL), `jxl_tiff_decoder.py` (JXL → TIFF), `jxl_jpeg_transcoder.py` (JPEG, PNG and JXL) and `jxl_recompressor.py` (JXL → JXL), driven by `jxl_photo.py`, [the wizard](README_jxl_tools.md). Every job of the wizard is also one command line.

Before the first job: `python jxl_photo.py setup` checks the tools and the Python packages, downloads what is missing with your yes, and keeps which libjxl, ExifTool and ImageMagick jxl-photo runs ([install.md](install.md#which-programs-jxl-photo-runs)). Every setting and flag, with its default: [settings.md](settings.md). The menu checks GitHub for a new release at most once a day and only adds a line; it downloads nothing ([new release notice](README_jxl_tools.md#new-release-notice)).

**On this page:** [Archive TIFFs](#archive-tiffs-as-jxl-masters) · [TIFFs back](#get-a-tiff-back) · [Film scans](#film-scans) · [JPEGs](#archive-jpegs-without-loss) · [Copies](#copies-for-sharing) · [Deleting](#delete-the-originals-safely) · [Large libraries](#large-libraries) · [Re-runs](#re-runs) · [Metadata and colour](#metadata-and-colour) · [Explorer and viewers](#windows-explorer-and-viewers) · [Safety nets](#safety-nets) · [For programs](#for-other-programs) · [What it does not do](#what-it-does-not-do)

## Archive TIFFs as JXL masters

- **16-bit masters, lossless or near-lossless.** One JXL per TIFF at its own bit depth: `--distance 0` is pixel-identical; the default, `0.1`, is about a tenth of the TIFF. [Which distance](guide_archive_tiffs.md#which-distance)
- **The exact colour profile, lossy files included.** The original ICC travels byte for byte in the JXL's XMP, where plain `djxl` would give a lossy file a generic profile. [What is kept](guide_archive_tiffs.md#what-is-kept)
- **The metadata, whole.** The EXIF as it is stored (an aperture of f/2.83 stays 2.83), the XMP as one block (keywords, ratings, a scanner's own settings), the IPTC block and a scanner's private tags and Photoshop block (up to 4 KB each as markers, larger ones up to 64 MB each in a box of the master). [What is copied](README_jxl_tiff_encoder.md#metadata-what-is-copied)
- **Multi-page TIFFs.** One JXL per page, each with its own profile and EXIF; embedded preview pages are kept, except Capture One's tiny one, which is recorded and rebuilt. [Multi-page TIFFs](behavior_and_limitations.md#multi-page-tiffs-every-page-is-converted-by-default)
- **8-bit TIFFs are archived lossless** at `d=0.1` and below, where lossless is smaller than lossy (`--eight-bit-distance`, default: `auto`). [8-bit TIFFs](README_jxl_tiff_encoder.md#8-bit-tiffs-are-archived-lossless-at-low-distances-eight_bit_distance)
- **Where the JXLs go.** Nine modes: next to each TIFF, in a subfolder, in one flat folder, or only inside your export folders (`_EXPORT` by default, `--export-marker` for another name) for Capture One and Lightroom layouts. [Modes](modes.md#the-modes-at-a-glance)
- **A JPEG exported again** replaces its JXL, and the old one is kept aside whole (`--new-export replace`, JPEG to JXL without loss). [When](behavior_and_limitations.md#a-jpeg-exported-again)
- **The same folders in another place** (`--mode 2 --keep-folders`, in all four scripts). [Keeping the subfolders](modes.md#keeping-the-subfolders-in-mode-2)
- **Folders left out by name** (`--exclude-folders`). [Leaving folders out](modes.md#leaving-folders-out)
- **A dry run first.** `--dry-run`, or `[d]` in the wizard, lists every output and writes nothing. [Quick start](guide_archive_tiffs.md#quick-start)
- **Grey or RGB, with an extra channel** (alpha, or a scanner's infrared), one page or several. [The encoder at a glance](README_jxl_tiff_encoder.md#at-a-glance)
- **Checked as it writes, on request.** `--verify-roundtrip` decodes every page and compares it with its TIFF page before the JXL takes its final name. [Check a round trip](guide_archive_tiffs.md#check-a-round-trip-yourself)
- **Profiles with quirks.** Kodak's ProPhoto profile, a near miss of the ICC standard, goes to cjxl as it is, which changes no pixel (`--d50-patch auto` patches it, if you prefer); a profile cjxl refuses in a lossless encode stays in the XMP, and the page is encoded without it. [The D50 patch](design_notes.md#the-d50-patch)
- **A TIFF it cannot keep faithfully** (CMYK, palette, 10- or 12-bit, float samples) is an error for that file, and the TIFF is left as it is. [The encoder at a glance](README_jxl_tiff_encoder.md#at-a-glance)

## Get a TIFF back

- **The TIFF in its original profile**, every page at its own bit depth, with the EXIF, XMP, IPTC block and private tags. [Get the TIFF back](guide_archive_tiffs.md#get-the-tiff-back)
- **A split multi-page TIFF comes back as one file.** A group with a page missing is still decoded and reported, and a delete keeps its JXLs. [Reconstruction](README_jxl_tiff_decoder.md#multi-page-tiff-reconstruction)
- **A small JPEG preview page**, as Capture One writes in its own TIFFs (default: on; `--no-preview` leaves it out). [JPEG preview](README_jxl_tiff_decoder.md#jpeg-preview)
- **16-bit by default, 8-bit for delivery** (`--depth 8`), ZIP-compressed (`--compression lzw` or `none` for others). [The decoder's options](README_jxl_tiff_decoder.md#options)
- **Any JXL**, not only the toolkit's: a file without the profile copy gets the profile djxl describes. [Decode modes](README_jxl_tiff_decoder.md#decode-modes)
- **Your originals and edits are safe from it.** A TIFF the decoder did not write is never decoded over, and neither is a decode you edited since. [Original TIFFs are never overwritten](README_jxl_tiff_decoder.md#original-tiff-masters-are-never-overwritten)
- **Check it yourself** with ExifTool and ImageMagick, in a few commands. [Check a round trip](guide_archive_tiffs.md#check-a-round-trip-yourself)

## Film scans

- **Archived lossless by default** (`--scan-distance`, default: `0`), whatever the run's distance: a scan can only be redone by scanning again. [Film scans](guide_archive_tiffs.md#film-scans-and-8-bit-tiffs)
- **Recognised on their own:** known scanner software, an infrared page or channel, or neither a Software tag nor camera EXIF; the run lists the folders it took for scans. [Film scans are archived lossless](README_jxl_tiff_encoder.md#film-scans-are-archived-lossless-scan_distance)
- **The infrared channel and the scanner's settings come back.** A SilverFast scan decoded back opens with its IR channel and dust removal recognised; other scanner programs were not tested, so archive and decode one file first. [Scanner software](README_jxl_tiff_encoder.md#film-scans-and-their-scanner-software)
- **Scanner colour profiles** are tested once each before a lossy encode, so a profile cjxl cannot apply does not give a black image; the profile still travels in the XMP. [The cautious ICC test](design_notes.md#scanner-profiles-and-the-cautious-icc-test)
- **Copies leave the infrared out**, and the recompressor copies a scan as it is rather than re-encode it lossy (`--on-scan`, default: `copy`). [Resize and sharpening](guide_copies.md#resize-and-sharpening)

## Archive JPEGs without loss

- **12 to 20 % smaller, the same JPEG back.** The JPEG's own data is repacked into a JXL that rebuilds the original file byte for byte, metadata and all. [In short](guide_jpeg_archive.md#in-short)
- **No dependence on this toolkit to get them back:** libjxl's own `djxl` rebuilds the same JPEG, with every libjxl from 0.11 on. [Get the original JPEG back](guide_jpeg_archive.md#get-the-original-jpeg-back)
- **A checksum file** (`checksums.md5`) beside the archives records which JPEG each JXL holds; it is the proof a delete needs. [The checksum file](guide_jpeg_archive.md#the-checksum-file)
- **Phone photos whole:** an HDR gain map, a Motion Photo's video (up to 4.26 MB; with a longer one the photo stays a JPEG) and a camera's preview images stay in the archive. [Phone photos](guide_jpeg_archive.md#phone-photos)
- **Lossy instead, when size matters more** (`--force-convert`, default distance `1.0`); a JPEG whose gain map or video the JXL cannot hold is never deleted for it. [Lossy instead](guide_jpeg_archive.md#lossy-instead)
- **What a lossy convert leaves out is said per file** (a JPEG's comment or a phone's own APP segment, a PNG's private chunk or more than 4 KB of its `pHYs`, `tIME` and text chunks), and such a source is never deleted for it. [What is left out](behavior_and_limitations.md#what-a-lossy-jpeg-or-png--jxl-leaves-out)
- **A PNG's chunks come back.** Its resolution (`pHYs`), date (`tIME`), significant bits (`sBIT`), background (`bKGD`) and text chunks, up to 4 KB, travel in the JXL as markers; a PNG exported from it gets them back, without the colour chunks the PNG did not have. [What is left out](behavior_and_limitations.md#what-a-lossy-jpeg-or-png--jxl-leaves-out)
- **Rotated JPEGs** keep their orientation, in the archive and in a JPEG made back from a lossy JXL. [Rotated JPEGs](guide_jpeg_archive.md#rotated-jpegs)
- **Archives from old versions** (v2.0.0 to v2.0.3) are audited and repaired by `--repair-jbrd` or menu 7. [Repair archives](guide_jpeg_archive.md#repair-archives-from-old-versions)
- **A file that is not really a JPEG** (a PNG named `.jpg`) is an error, never a lossy JXL passed off as an archive. [When something goes wrong](guide_jpeg_archive.md#when-something-goes-wrong)
- **PNGs to JXL**, lossy or lossless, with the same script. [The transcoder](README_jxl_jpeg_transcoder.md)
- **One command for a mixed folder:** with no flag the transcoder picks the operation from each file, a JPEG archived, an archive turned back into its JPEG. [Auto Mode](modes.md#auto-mode)

## Copies for sharing

- **A lighter 16-bit JXL** of each master (distance `1.0` by default, about 6 MB for 45 MP), in the master's colour space or another. [A lighter copy](guide_copies.md#a-lighter-16-bit-jxl-copy)
- **JPEGs and PNGs** (8- or 16-bit) for phones, the web or a print lab. [JPEG or PNG](guide_copies.md#jpeg-or-png-for-sharing)
- **Colour conversion** to sRGB, Adobe RGB or a lab's own profile, from the master's real profile, at 16 bits. [Colour conversion](guide_copies.md#colour-conversion)
- **Resize and output sharpening**, `screen` and `print` calibrated against Capture One's presets of the same names. [Resize and sharpening](guide_copies.md#resize-and-sharpening)
- **Names and folders of your choice**, and `--rename-from`/`--rename-to` to put the colour space in the file name. [Names and folders](guide_copies.md#names-and-folders)
- **Copies follow their masters.** Each copy records its recipe; a newer master or another recipe makes it again, the rest is skipped. [What a re-run redoes](guide_copies.md#what-a-re-run-redoes)
- **A copy is never taken for a master:** never in place, never deleting, never written over a file that is not one of its own copies. [A copy never replaces a master](guide_copies.md#a-copy-never-replaces-a-master)
- **A 16-bit PNG may replace its master** behind its checks; a JPEG or an 8-bit PNG never does. [What each conversion proves](guide_delete_safely.md#what-each-conversion-proves-before-it-deletes)
- **Exports you retouched** are not written over by the next run; `--overwrite` replaces them with a warning naming each one. [An export you edited](README_jxl_jpeg_transcoder.md#an-export-you-edited-is-not-written-over)
- **Smaller archives in one step.** The recompressor takes masters to a coarser distance in one generation of loss, and refuses re-encodes that would only add loss. [Recompress an archive smaller](guide_copies.md#recompress-an-archive-smaller)

## Delete the originals safely

- **Never a default:** `--delete-source`, or `[D]` in the wizard's mode step, in any mode. [In short](guide_delete_safely.md#in-short)
- **Each source is deleted only after its output is written and checked**, and for lossless runs proven identical: the same pixels, or the same JPEG bytes. A lossy run proves the same picture or the right file. [What each conversion proves](guide_delete_safely.md#what-each-conversion-proves-before-it-deletes)
- **When a check cannot tell, the source stays**, with a `KEEP` line naming the reason. [What is never deleted](guide_delete_safely.md#what-is-never-deleted)
- **A typed confirmation**: `yes` for most lossless runs, the current time for a lossy one (the decoder and the wizard always ask for the time); a run with no one to answer is cancelled. [The confirmation](guide_delete_safely.md#the-confirmation)
- **An interrupted archive is finished** by `--delete-skipped`, which makes every existing output prove itself first. [Finishing an interrupted archive](guide_delete_safely.md#finishing-an-interrupted-archive)
- **A JXL above distance 0.1 is not an archive:** it is written, and the TIFF is kept. [Above distance 0.1](behavior_and_limitations.md#above-distance-01---delete-source-keeps-the-tiff)
- **A master that fails its check** is set aside as `<name>_jxlphoto-error.jxl`; the TIFF stays, and the next run encodes it again. [If a check fails](guide_delete_safely.md#if-a-check-fails)
- **Every photo that did not become a perfect JXL is named**, with its class and reason: at the end of the run, in `--summary-json`, in the wizard's summary, in `jxlphoto_not_perfect.txt` of its folder, and in the JXL itself when part of the source is left out (`jxlphoto-leftout:`). [The list](guide_delete_safely.md#the-list-of-imperfect-outputs)
- **Or its original goes to the destination too** (`--on-imperfect complete|all`, the wizard's *Imperfect photos*): copied (the source stays, also in a run that deletes) into the JXL's folder under its own name, never over a file; or, in a TIFF run that deletes, moved (`--move-originals`, the wizard's `[m]`): copied, compared byte for byte, then the source deleted. [The complete destination](guide_complete_destination.md)

## Large libraries

- **Almost all of a run's time goes to the codec:** parallel workers, images handed between programs in memory, each output written once, ExifTool kept open. [Performance](performance.md)
- **Workers capped to the free memory**, so a high `--workers` does not run the machine out of memory. [RAM per worker](README_jxl_tiff_encoder.md#ram-per-worker)
- **A staging folder** (`--staging`) on a fast disk, with outputs moved to their place when done; `--clean-staging` first clears what earlier runs left there. [What is worth changing](speed_and_checks.md#what-is-worth-changing)
- **Folder lists (manifests):** a CSV with one row per folder, each with its own mode and options, checked as a whole before anything runs. [Manifests](README_manifest.md). The window makes them too, in [Lists](window_lists.md)
- **Links to other folders or disks** (junctions, symbolic links): modes 6 and 7 go through none by themselves and name each one; `--link`, or `--links` with a file for many, says what to do with it. [Links in the library](modes.md#modes-6-and-7)
- **Auto Mode** reads a folder tree and suggests a mode, or writes the folder list for you. [Auto Mode](modes.md#auto-mode)
- **A guided job in the wizard:** task, folder, mode, quality, then one review screen with every option, its value and where it came from; `[c]` prints the command line. [New job](README_jxl_tools.md#new-job-menu-1)
- **Repeat last job** (menu 2) runs it again on the same or another folder. [Main menu](README_jxl_tools.md#main-menu)
- **Presets** save a job under a name, to run from the menu, from Task Scheduler without questions, or from the window's [Sync](window_sync.md#presets-you-already-have). [Run a preset without the menu](automation.md#run-a-preset-without-the-menu)
- **Two files on one output** stop the run before it writes, in a single run and across the rows of a folder list. [Two files on one output](modes.md#two-files-on-one-output)
- **A long planning shows its progress** with the time left, so a run on a hard disk is not mistaken for a stuck one. [A run seems stuck or slow](messages.md#a-run-seems-stuck-or-slow)
- **Paths as they really are:** Japanese names, `[ ]`, spaces, `%`, paths over 260 characters, sources on another drive than the temp folder. [Paths](design_notes.md#paths)
- **What can be turned off for speed, and the risk of each.** [Speed and checks](speed_and_checks.md)

## Re-runs

- **Smart sync:** the TIFF encoder and decoder redo only what is newer than its output; the transcoder skips existing outputs unless asked (`--sync`, `--overwrite`). [Re-runs](behavior_and_limitations.md#default-re-run-behavior-differs-per-script)
- **A TIFF restored from a backup** with a new date but the same bytes is not encoded again. [Run it again](guide_archive_tiffs.md#run-it-again)
- **What a re-run redoes**, for masters and for copies, in one table. [What a re-run redoes](behavior_and_limitations.md#what-a-re-run-redoes)
- **Renamed or moved folders:** `--restamp-moved`, or menu 5, updates the masters' path records in seconds, without re-encoding; `--restamp-then-sync` does that and goes on as a sync. [Renamed folders](behavior_and_limitations.md#renamed-folders-and-the-overwrite-guard)
- **Archives made before the toolkit's marks** are checked against their TIFF and stamped by `--provenance adopt`. [Finishing an interrupted archive](guide_delete_safely.md#finishing-an-interrupted-archive)
- **Ctrl+C** lets the files in progress finish and deletes nothing more; run the same command again to go on. [Stopping a run](guide_delete_safely.md#stopping-a-run)

## Metadata and colour

- **Your metadata is copied; the toolkit adds a few fields:** the original ICC, the encode record, a few `jxlphoto-*` marks and one history entry per write, with no readable path or name. [Metadata written](metadata_written.md)
- **The encode record** (`gen=1 | cjxl d=0.1 e=7`) tells later runs how a file was made, and guards against piling up generations of loss. [The encode record](metadata_written.md#the-encode-record)
- **EXIF and XMP are carried as stored:** every tag with its own bytes, maker notes whole, the XMP as one block. ExifTool 12.71 or newer is what the scripts are tested with; an older one runs with a warning and the metadata check keeps the sources where it added tags. [Metadata written](metadata_written.md), [install](install.md)
- **IPTC fields** go into the XMP, since a JXL has no IPTC box. [IPTC copied into the XMP](metadata_written.md#iptc-copied-into-the-xmp)
- **How a JXL stores colour**, and why a lossy one needs the profile copy. [Colour internals](jxl_color_internals.md)
- **What a JXL cannot hold:** Photoshop layers, odd bit depths, a Photoshop resources block over 64 MB. [What a JXL cannot hold](behavior_and_limitations.md#what-a-jxl-cannot-hold)

## Windows Explorer and viewers

- **Fast, colour-managed thumbnails** with [jxl-thumb](https://github.com/rsilvabr/jxl-thumb): the outputs carry a 768 px preview it shows at once, even for a lossless 45 MP master. The Windows program brings it and turns it on in *Settings*, *Programs*. [Explorer thumbnails](README_jxl_tiff_encoder.md#explorer-thumbnails-explorer_thumbnail---explorer-thumbnail)
- **Thumbnails for the JXLs you already have**, without re-encoding: menu 6, or `--refresh-explorer-thumbnails`. [Maintenance menus](README_jxl_tools.md#maintenance-menus)
- **EXIF IrfanView can read:** plain metadata boxes, the Exif first, before the image data. JXLs of other programs get the same from menu 6, without re-encoding. [Viewers](messages.md#viewers)
- **Viewer quirks explained:** muted colours, a wrong "sRGB" label, slow thumbnails. [Viewers](messages.md#viewers), [colours look wrong](messages.md#colours-look-wrong)

## Safety nets

- **A file is never written over on an old judgement:** a source changed during the run, or an output changed after it was judged, is left alone. [Details](behavior_and_limitations.md#a-file-changed-during-a-run-is-never-deleted-or-written-over-on-an-older-judgement)
- **A master changed on the disk is never decoded, replaced or trusted:** every JXL encoded from pixels carries an integrity record of its picture data, checked first. [Details](behavior_and_limitations.md#a-jxl-changed-since-it-was-written-is-an-error-never-decoded-replaced-or-deleted-on-its-word)
- **Every output records the source that made it**, so a re-export into a folder that now holds another photo's master is refused (the overwrite guard). [Renamed folders and the overwrite guard](behavior_and_limitations.md#renamed-folders-and-the-overwrite-guard)
- **Another photo under a name that is used** (a second camera, a counter past 9999) is refused, by its capture time and its picture. Scans without a time are asked only in a run that deletes, or where the original was set aside, or deleted by the run that made its JXL (since v3.0.0-beta2); elsewhere a newer scan can replace the older one's output, so give each roll a folder of its own. `--undated-other-scene replace` writes over the older output where such a scan would be refused, and names it. [Another photo of the same name](behavior_and_limitations.md#another-photo-of-the-same-name)
- **Every output but a lossless JPEG archive is read back and compared with its source's metadata**, tag by tag: what it cannot hold keeps the source, anything unexpected is the file's error. [The messages](messages.md#metadata-check-n-differences-in-the-log)
- **A refused or kept file says why** in one log line. [A file was refused](messages.md#a-file-was-refused), [a file was kept](messages.md#a-file-was-kept)
- **Settings that protect files** (deleting, confirmations, checks) cannot be changed from the settings file. [Safety settings](settings.md#safety-settings)
- **Mixed releases are caught:** a script next to a shared module of another version stops with one line. [Errors at the start of a run](messages.md#errors-at-the-start-of-a-run)

## For other programs

- **Exit codes** with one meaning across the four scripts. [Exit codes](automation.md#exit-codes)
- **One log per run**, and `JXLPHOTO_LOG_DIR` to move every log elsewhere. [Logs](automation.md#logs)
- **A machine-readable summary** at the end of a run (`--summary-json`). [Summary for programs](automation.md#summary-for-programs)
- **Serve mode** (`--serve`): one process converts many files, one JSON job per line; encoder, decoder and transcoder. [Serve mode](automation.md#serve-mode)
- **The scripts as subcommands:** `jxl_photo.py encode|decode|recompress|transcode`. [Scripts as subcommands](automation.md#scripts-as-subcommands)
- **Scheduled runs**, several presets in one task, and a window that stays open on failure. [Scheduling on Windows](automation.md#scheduling-on-windows)
- **Its own programs:** jxl-photo can run a libjxl, ExifTool and ImageMagick of its own, before the PATH, with another libjxl for masters. [Which programs jxl-photo runs](install.md#which-programs-jxl-photo-runs)
- **The setup as JSON** (`setup --json`), for a program with its own window, as JXL Photo's is. [The setup for programs](automation.md#the-setup-for-programs)
- **Settings without editing the scripts:** a settings file, read by every script and edited from the wizard's menu 9; empty `JXLPHOTO_SETTINGS` turns it off for a program that must not depend on it. [Three ways to change a setting](settings.md#three-ways-to-change-a-setting)

## What it does not do

- **It is not a RAW converter.** It starts from what your editor exports: TIFFs, JPEGs and PNGs.
- **It is not a viewer or an editor.** Viewing a JXL needs a program that reads JPEG XL ([viewers](messages.md#viewers)).
- **The TIFF encoder makes masters only:** no colour conversion, resize or sharpening there. Copies are made from the master ([why](design_notes.md#the-encoder-writes-masters-only)).
- **No CMYK, palette, 10- or 12-bit or float TIFFs**, and no Photoshop layers: the JXL holds the flattened image, and such a TIFF is never deleted.
- **No CMYK output and no HDR output.** Copies are 8-bit JPEGs, 8- or 16-bit PNGs and 16-bit JXLs, in RGB or grey ([is it for you?](guide_copies.md#is-it-for-you)).
- **No gain map in a lossy JXL:** cjxl and djxl cannot write or apply one yet, so the lossy JXL of a phone's HDR photo holds the standard picture only ([gain maps](behavior_and_limitations.md#a-jpeg-with-an-hdr-gain-map-converted-lossy-to-jxl)).
- **No lossless archive of a JPEG cjxl cannot repack** (CMYK, 12-bit, 4:1:1 and arithmetic-coded JPEGs, a few progressive ones, and files with more than about 4 MB after the picture): such a JPEG stays a JPEG.
- **No unattended delete:** a preset that deletes or replaces files in place is refused when it runs without the menu ([run a preset](automation.md#run-a-preset-without-the-menu)).
- **No serve mode in the recompressor.**
- **Windows is where it is made and tested;** the install page and every example are written for Windows.

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

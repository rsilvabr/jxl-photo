# What's new, release by release

The short version: what you will notice in each release and whether you
need to do anything. Newest first. The technical notes of every release
are in [version_history.md](version_history.md), what to check when
upgrading in [upgrading.md](upgrading.md), and the same notes are published
as [GitHub Releases](https://github.com/rsilvabr/jxl-photo/releases).

## At a glance

| Version | Date | Highlights |
|---------|------|------------|
| [v3.0.0-beta2](version_history.md#v300-beta2) | 2027-01-01 | Test version. *Compare* shows several qualities side by side; the window in Japanese; Sync knows an event with a new name and makes JPEGs exported again anew after your yes; *Care of the archive* looks after finished files; originals set aside stay protected when their folder gets a new name |
| [v3.0.0-beta1](version_history.md#v300-beta1) | 2026-12-26 | Test version. The first with a window: see what each quality costs, convert with a click, get the TIFF or JPEG back, keep one folder or many up to date, set checked originals aside. Everything the program did before works in its menu; mode 2 can keep the subfolders (`--keep-folders`) |
| **[v2.31.3](version_history.md#v2313)** | 2026-12-23 | A smaller copy (a `--depth 8` or `--none` decode, a resized export) never replaces its master, and another photo under a used name is refused, by capture time and picture; undated scans are asked in a run that deletes (`--undated-other-scene`); the setup chooses which libjxl, ExifTool and ImageMagick run; the lossy pixel check asks for the worst part; SilverFast scans that name a camera come back without a flag |
| [v2.31.2](version_history.md#v2312) | 2026-12-20 | The same command lines make the same files. Every photo that did not become a perfect JXL is named, with its reason; on request its original is copied beside its JXL (`--on-imperfect complete\|all`, the wizard's *Imperfect photos* row) or moved there (`--move-originals`); the transcoder checks the pixels of every lossy JXL it writes; `--strip` with `--delete-source` refused, `--run-preset` exits 2 for a preset it refuses |
| [v2.31.1](version_history.md#v2311) | 2026-12-11 | Damaged TIFFs, JPEGs and PNGs are errors, never converted nor deleted; every master carries an integrity record of its picture data; deletes compare pixels first; every output is read back and its metadata compared with its source's, and what it cannot hold keeps the source; EXIF and XMP carried as stored; a PNG's chunks and a TIFF's large tags travel in the master; the TIFF that comes back keeps each page's own tags; Ctrl+C lets the files in progress finish |
| [v2.31.0](version_history.md#v2310) | 2026-11-23 | Faster with the same files (archiving, decoding and deleting about a fifth faster, sRGB copies 8–38 %, recompression 15 %); safer deletes in many edge cases; film scans; exact EXIF values; `--serve` and `--verify-roundtrip` for programs |
| [v2.31.0-rc8](version_history.md#v2310-rc8) | 2026-11-23 | Pre-release. A run that deletes keeps the original in more edge cases (a Motion Photo, a JXL with extra channels, a copy out of staging that changed, a mark ExifTool could not read, a PNG export the run did not write); multi-page documents stay whole after a Ctrl+C or a page held open; long paths, another program's bare JXL and three wizard combinations no longer stop a run |
| [v2.31.0-rc7](version_history.md#v2310-rc7) | 2026-11-22 | Pre-release. Film scans: VueScan's infrared no longer taken for transparency, grey profiles really tested, no copy of a SilverFast infrared page; the JPEG recovery deletes an archive only on its checksum, a 16-bit PNG keeps a master with TIFF tags, adopt no longer takes a burst frame for the archived photo; auto mode's `--sync` resume and "convert to sRGB" on JPEG archives work |
| [v2.31.0-rc6](version_history.md#v2310-rc6) | 2026-11-22 | Pre-release. A later page of a multi-page TIFF no longer comes out turned upside down (rc5); a manifest's "no" to deleting converted originals reaches every row, and a missing Source no longer stops the other rows; settings changed in the wizard reach the next job; plain JXL → JXL recompression 15 % faster |
| [v2.31.0-rc5](version_history.md#v2310-rc5) | 2026-11-22 | Pre-release. Safer deletes in a few unusual setups; a failed check before a delete is an error; Ctrl+C finishes the files in progress; each wizard task remembers its own values; faster archiving and sRGB copies, the same files; everything in v2.31.0-rc4 |
| [v2.31.0-rc4](version_history.md#v2310-rc4) | 2026-11-22 | Pre-release. Error messages on one line with their whole cause; a TMP of 261 characters or more refused; `jxl_photo.py encode` and the other script commands start a little sooner; everything in v2.31.0-rc3 |
| [v2.31.0-rc3](version_history.md#v2310-rc3) | 2026-11-22 | Pre-release. Archiving, decoding and deleting runs 18–22 % faster; exact EXIF values; a temp folder with `%` refused; the failed files listed again at the end; `--serve` for programs; a known-issues page; everything in v2.31.0-rc2 |
| [v2.31.0-rc2](version_history.md#v2310-rc2) | 2026-11-20 | Pre-release. sRGB copies converted without ImageMagick or a temporary image: 8–38 % faster depending on the temp folder's disk, the same copies; everything in v2.31.0-rc1 |
| [v2.31.0-rc1](version_history.md#v2310-rc1) | 2026-11-20 | Pre-release. `--verify-roundtrip` also checks when nothing is deleted: every page of a TIFF → JXL run is compared with its TIFF before it gets its final name |
| [v2.30.2](version_history.md#v2302) | 2026-11-15 | Copies and decodes take between half and a third of the time for a 45 MP photo; far less written to the disk (archiving a 45 MP photo: 79 MB instead of 520 MB); the same files byte for byte |
| [v2.30.2-rc2](version_history.md#v2302-rc2) | 2026-11-14 | Pre-release. Copies, decoded TIFFs and the check before a delete without a full-size temporary image; each master written once; planning reads a few KB per JXL; the same files byte for byte |
| [v2.30.2-rc1](version_history.md#v2302-rc1) | 2026-11-14 | Pre-release. Explorer thumbnails no longer write the whole photo to the temp folder: the same thumbnails, much faster when the temp folder sits on a slow disk |
| [v2.30.1](version_history.md#v2301) | 2026-11-14 | The wizard's checks read every option the run gets; libjxl 0.13.0 supported: JPEG archives every libjxl rebuilds bit for bit, alpha channels kept |
| [v2.30.1-rc2](version_history.md#v2301-rc2) | 2026-11-14 | Pre-release. Tested with libjxl 0.13.0: with it, a JPEG archive is still rebuilt bit for bit by every libjxl since 0.11, and a lossy encode keeps an all-opaque alpha channel; everything in v2.30.1-rc1 |
| [v2.30.1-rc1](version_history.md#v2301-rc1) | 2026-11-13 | Pre-release (test releases are now named `-rcN`). The wizard's manifest check and delete preview read every option the run gets; a file row in mode 2 with an empty Destination runs; the count and the check as fast as before v2.30.0 |
| [v2.30.0](version_history.md#v2300) | 2026-11-13 | Archiving a TIFF takes about half the time; flags must be written in full; the history names the libjxl version; modes 6/7 of the decoder and the transcoder with an output folder land next to the library's own export folder |
| [v2.30.0_beta1](version_history.md#v2300_beta1) | 2026-11-13 | Pre-release. Faster metadata writing; flags must be written in full; the history names the libjxl version; a PNG named `.jpg` is refused by the lossless JPEG transcode |
| [v2.29.1](version_history.md#v2291) | 2026-11-13 | A release is six files that go together; yes/no answers read the same way on both wizard screens; the scripts' detail lines reach the log file |
| [v2.29.0_beta1](version_history.md#v2290_beta1) | 2026-11-12 | Pre-release. A release is six files that go together: the five scripts and `jxl_photo_common.py`, the code they share; nothing changes in what they do |
| [v2.28.0](version_history.md#v2280) | 2026-11-11 | A small Photoshop resource block of a TIFF comes back in the decoded TIFF; JPEG/PNG copies drop the TIFF-tag markers; no copy of a camera TIFF's thumbnail page; resized copies work in a folder named like `100%off` |
| [v2.27.1](version_history.md#v2271) | 2026-11-11 | A lossy JPEG → JXL keeps a JPEG whose HDR gain map the JXL does not hold; the way out of unparseable maker notes named for more exiftool wordings |
| [v2.27.0](version_history.md#v2270) | 2026-11-11 | A TIFF's IPTC data reaches the master and comes back in the decoded TIFF; the encoder's sync skips a TIFF with a newer date and the same content; a lossy JPEG → JXL of a JPEG with a broken thumbnail IFD converts |
| [v2.26.1](version_history.md#v2261) | 2026-11-10 | A rotated JPEG's archive is shown the right way up even without `jxlinfo`; PNGs and turned-back JPEGs keep the camera's `InteropIndex` |
| [v2.26.0](version_history.md#v2260) | 2026-11-10 | The JPEG of a rotated JPEG's archive comes back as the camera wrote it; JXL → PNG of camera JPEGs and resizing sources with the standard sRGB profile work; `--exiftool-ignore-minor` |
| [v2.25.3](version_history.md#v2253) | 2026-11-10 | A rotated JPEG's archive decodes upright; `--delete-source` keeps layered TIFFs and float/animated JXLs; 10/12-bit TIFFs refused; a failed move out of staging is an error |
| [v2.25.2](version_history.md#v2252) | 2026-11-10 | Two runs at once never write over each other's output; a lossy decode with `--sync` leaves the camera's JPEG alone; flush to disk before every delete |
| [v2.25.1](version_history.md#v2251) | 2026-11-08 | The new-release notice shown on the next start; `D` checks for releases; a missing `TEMP_DIR` created by the JPEG transcoder too |
| [v2.25.0](version_history.md#v2250) | 2026-11-06 | The TIFF's byte order kept in masters, copies and decoded TIFFs; a new JPEG quality redoes the JPEG copies |
| [v2.24.0](version_history.md#v2240) | 2026-11-06 | The encode record leaves the Title for the XMP History; 8-bit TIFFs lossless at `d=0.1` and below; typical file sizes next to every distance in the wizard |
| [v2.22.5](version_history.md#v2225) | 2026-11-04 | Each distance named in the wizard, masters and smaller copies; the film-scan distance on the review screen; distances up to 25 |
| [v2.22.1](version_history.md#v2221) | 2026-11-04 | Every wizard question on one question layer; same questions and command lines |
| [v2.22.0](version_history.md#v2220) | 2026-11-04 | The wizard by task: a New job and one review screen with every option; new menus; a JXL → JPEG never deletes the JXL; modes 6/7 anchor below the input |
| [v2.21.0](version_history.md#v2210) | 2026-11-04 | JPEG/PNG of cautious-strategy masters carry their real profile; less memory per worker; a failed metadata copy keeps the source |
| [v2.20.0](version_history.md#v2200) | 2026-11-03 | Hardening: an unreadable provenance record is refused, not overwritten; modes 6/7 skip the other scripts' folders; planning reports progress |
| [v2.19.2](version_history.md#v2192) | 2026-11-03 | IrfanView shows the EXIF of JPEG → JXL files; menu option 8 repairs older ones in place, proving the same JPEG comes back |
| [v2.19.1](version_history.md#v2191) | 2026-11-02 | IrfanView shows the EXIF of new JXLs again; menu option 9 repairs files written by v2.17.0–v2.19.0 in place |
| [v2.18.1](version_history.md#v2181) | 2026-11-01 | A recompressor sync plans only what it will process: up-to-date files are skipped without being read |
| [v2.17.0](version_history.md#v2170) | 2026-10-24 | Film scans archived lossless and never recompressed lossy unless asked; they keep what their scanner software needs (whole XMP, private tags); thumbnail pages kept by default, except Capture One's |

Every release since v1.0: [version_history.md](version_history.md#release-history).

## v3.0.0-beta2

A test version, after v3.0.0-beta1. Nothing has to be made again.

- **The window speaks Japanese,** beside English and Portuguese. It takes the language of your Windows; *Settings*, *Appearance*, *Language* changes it. Two new pages are in the three languages as well: [two choices before you convert](two_choices.md) and [every distance, with photos](distances.md).
- **Several qualities side by side.** In *Compare*, press V: the same place of your photo in up to nine pictures, the original, JPEG XL at several distances and a JPEG. They move together. Hide the names to test your eye, or save the view as one picture ([Compare](window_compare.md#several-side-by-side)).
- **How far can I edit?** *+2 stops* can be +4 or +6 now, and *Show me a hard place* finds the dark corner where a loss shows first. The list says about how large each quality will be, before it is made.
- **Masters up to distance 0.3.** *Near master* is 0.3 now, for those who are short of space: it stands 2 to 3 stops, where 0.1 stands 4. The recommendation stays 0.1, and *Free up space* takes TIFFs only up to there.
- **More choices in Convert:** your own sharpening, turned photos upright, TIFFs without a small preview, export folders with a name of your own. If you set something in the menu that changes the files, the window says so first ([More options](window_convert.md#under-more-options)).
- **Rename an event, and nothing is made twice.** Sync asks *Is “Alps” now called “Alps 2026”?* With your yes the folders of its JPEG XL files get the new name too ([Sync](window_sync.md#when-a-folder-gets-another-name)).
- **JPEGs exported again:** *Make these again…* packs them anew after your yes. The older files are kept apart, whole.
- **Another photo with a used name is named,** where it was skipped without a word: a second roll that starts at 0001 again, for example.
- **Free up space, and a new name for the folder:** the JPEG XL files that stand for your originals stay protected now. If you used it in v3.0.0-beta1 and renamed the folder since: [how to tell, and what to do](known_issues.md#after-free-up-space-and-a-new-name-for-the-folder-an-edited-photo-could-replace-the-originals-jxl--v300-beta1).
- **Links to other folders** (made with `mklink`) are no longer followed when you convert only what lies in the folders `_EXPORT`. Such a link could bring in the originals of another event. Each link is named now; to convert what lies behind one, open the link itself as a folder ([what to do](upgrading.md#v300-beta2-from-v300-beta1-or-v2313-more-is-asked-before-a-jxl-is-written-over)). Most libraries have none.
- **Care of the archive,** in *Settings*: do the packed JPEGs still come back, do the files still open, do IrfanView and Explorer find what they need? It can put in order what is not, also in JXLs of other programs, without compressing them again ([more](window.md#before-you-trust-it-with-an-archive)).
- **Small pictures in Explorer** come from a newer jxl-thumb (0.2.5). If you have them on, press *Use the newer version* in *Settings*, *Programs*.
- **The menu and the scripts** ask for a proof in more cases before they write over a JXL ([what is different](upgrading.md#v300-beta2-from-v300-beta1-or-v2313-more-is-asked-before-a-jxl-is-written-over)).

## v3.0.0-beta1

A test version, after v2.31.3. JXL Photo gets a window, and the Windows program and the scripts now come from one place. Converting, comparing and syncing only read your originals, unless you add [photo-origin-tag](window_sync.md#the-origin-of-each-photo) yourself.

- **Compare** shows your own photo at each quality, names what is recommended for its kind, finds the place where a difference is easiest to see, and brightens the shadows to see what an edit would find ([Compare](window_compare.md)).
- **Convert** makes masters, copies in sRGB, smaller copies and lighter JPEG XL files, packs JPEGs whole, and gives the TIFF or the JPEG back. The new files go into a new folder, or by one of the modes 0 to 8, shown on your own folders first ([Convert](window_convert.md)).
- **Sync** keeps folders up to date: it shows what is new and makes only that. Presets you have appear there too, each folder can be switched off, and the order can be changed ([Sync](window_sync.md)).
- **Lists** puts several folders into one job, each with its own place for the new files. Lists from the menu or from Excel can be changed too ([Lists](window_lists.md)).
- **Free up space** takes originals with a checked JPEG XL file out of the library, into a folder on the same drive, and puts them back. Deleting them for good is a second step, a week later ([Free up space](window_free_space.md)).
- **How much of the computer to use:** Light, Normal or Maximum, also while it runs.
- **History** lists what was done and the photos that need a look, and can do a conversion again ([the window](window.md)).
- **The menu and the scripts** do what they did. New: mode 2 can keep the subfolders in another place (`--keep-folders`), and a dry run says how many files it would replace.
- **Very large photos:** 16-bit photos above some 178 megapixels, such as stitched panoramas and large scans, are converted now. Earlier versions stopped at them with "Getting pixel data failed" ([which, and what to do](known_issues.md#a-16-bit-photo-above-some-178-megapixels-is-not-converted--all-versions-up-to-v2313-1147)).
- **Coming from the Windows program 2.x:** `jxl-photo.exe` opens the window now, the menu is `jxl-photo-cui.exe`. Commands and scheduled tasks go on as they are ([upgrading](upgrading.md#v300-beta1-the-windows-program-from-jxl-photo-exe)).

## v2.31.3

2026-12-23. The stable release after [v2.31.2](version_history.md#v2312). Your command lines, presets and manifests make the same files, except where a smaller copy or another photo would have taken a photo's place. One new choice: which programs run.

- **A smaller copy never replaces its master.** A `--depth 8` or `--none` decode, or a resized JPEG or PNG, left beside the JXL it came from is refused, not encoded over it; both files stay, exit code 1 ([what is refused, what goes through](behavior_and_limitations.md#a-copy-made-from-a-jxl-never-replaces-it)). Your edits and new exports go through as before.
- **Another photo under a used name is refused too:** a roll that starts again at 0001, a second camera. The capture times are compared, then the pictures. In a run that deletes, scans without a time are compared as well; `--undated-other-scene replace` writes over instead and names each one ([the rule](behavior_and_limitations.md#another-photo-of-the-same-name)).
- **Choose which libjxl, ExifTool and ImageMagick run,** for jxl-photo alone: `jxl_photo.py setup` keeps several versions and takes a link, an archive or a folder when a download fails, in the Windows program too. Nothing changes until you choose ([how](install.md#which-programs-jxl-photo-runs)).
- **Closer checks and film scans:** the check of a lossy page asks for its worst part too; SilverFast scans that name a camera, and a camera's maker note beside a second page, come back as TIFFs without a flag; a photo saved again during a run is that file's error.
- **Worth a look** if you decoded or exported into the original's own place, or used a name twice in a run that deletes: [known issues](known_issues.md#a-master-replaced-by-a-smaller-copy-made-from-it--before-v2313-1111-1113) shows how to find such files.

## v2.31.2

2026-12-20. The stable release after [v2.31.1](version_history.md#v2311); everything of its development versions is in it. The same command lines make the same files; nothing to do.

- **Every photo that did not become a perfect JXL is named,** with the reason: at the end of the run, in `--summary-json`, in the wizard's summary and in `jxlphoto_not_perfect.txt` in the destination folder; a JXL that leaves something out says so inside it too.
- **The complete destination, if you want it:** `--on-imperfect complete` or `all` (in the wizard, the review's *Imperfect photos* row) copies the original of such a photo into its JXL's folder, under its own name. The source stays where it is. The default is still to list only ([the guide](guide_complete_destination.md)).
- **Or moved:** `--move-originals` (TIFFs, in a run that deletes; the row's `[m]`) copies the original, checks it byte for byte and the JXL's pixels, and only then deletes the source. Any doubt keeps the source.
- **The transcoder checks the pixels of every lossy JXL it writes,** with or without a delete.
- **Clearer refusals:** `--strip` with `--delete-source` is refused; `--run-preset` exits 2 when it refuses a preset before it starts. A TIFF with layers and DNG private data converts again; the encode record names the distance cjxl really used.

## v2.31.1

2026-12-11. The stable release after [v2.31.0](version_history.md#v2310); everything of its development versions is in it. Most of it closes edge cases.

- **Damaged files are errors:** a TIFF, JPEG or PNG that is damaged or cut short is never converted nor deleted (the codecs used to fill the missing part and say OK).
- **An integrity record in every master:** a master changed on the disk since it was written is an error, never decoded, replaced or trusted to delete its source. Do not recompress with an older version what this one wrote ([upgrading](upgrading.md)).
- **Every output is read back:** its metadata is compared with its source's; what an output cannot hold (a JPEG's comment, an XMP copied field by field) is said per file (`Metadata left out`) and the source is kept, and any other difference is that file's error. EXIF and XMP are copied as stored: maker notes whole, no tag invented. The check is cautious with outputs an earlier version wrote: it may keep a source over a minimal difference ([known issues](known_issues.md)).
- **Safer deletes:** a JPEG, PNG or JXL is deleted only after its pixels are compared (a finer master is asked for more); what a lossy conversion leaves out is named per file and the source kept; a TIFF encoded above distance 0.1 is kept.
- **The TIFF that comes back is the TIFF that went in:** each page keeps its own resolution, EXIF, XMP and bit depth; the whole IPTC block and a TIFF's large private tags travel.
- **Smoother runs:** Ctrl+C lets the files in progress finish; the wizard checks what you type against the scripts and `<` goes back one step; `jxl_photo.py setup` checks the tools on PATH. ExifTool 12.71 or newer is the tested minimum (an older one only warns).

## v2.31.0

2026-11-23. The stable release after [v2.30.2](version_history.md#v2302); everything of the eight test releases is in it.

- **Faster, with the same files:** archiving, decoding and deleting runs about a fifth faster (ExifTool stays open, the decoder writes each TIFF's metadata once); sRGB copies 8–38 % faster; plain recompression 15 % faster.
- **Safer deletes:** many edge cases closed in what a run that deletes keeps — colour-converted or resized exports, JPEG archives, masters with their TIFF's tags, Motion Photos, multi-page documents — and Ctrl+C finishes the files in progress without deleting anything more.
- **Film scans:** VueScan's RGB + infrared scans no longer have their infrared taken for transparency, and grey colour profiles are really tested. If you archived such scans before, [known issues](known_issues.md) shows how to fix them by hand.
- **Exact metadata:** EXIF values copied exactly (a lens's f/2.83 no longer becomes f/2.8), each page of a multi-page TIFF with its own EXIF.
- **For programs:** `--serve` converts many files in one process, and `--verify-roundtrip` checks every page.

[Technical notes](version_history.md#v2310) · [what to check](upgrading.md)

## v2.31.0-rc8

2026-11-23. The eighth test release (pre-release) of v2.31.0; the last stable release is [v2.30.2](version_history.md#v2302).

- **Hardening of the deletes:** a run that deletes keeps the original in more edge cases — a Motion Photo JPEG (its video is not in a lossy JXL), a JXL with extra channels a TIFF or a PNG cannot hold, a copy out of the staging folder that changed on the way, a colour profile or a mark that ExifTool could not read, and a 16-bit PNG export the run did not write itself.
- **Multi-page documents stay whole:** a Ctrl+C during the deletes, or a page held open by a viewer during an in-place recompression, no longer leaves a document half replaced or half deleted.
- **Runs that stopped:** resized or colour-converted JPEG/PNG copies on long paths, another program's JXL copied as it is, and three combinations the wizard accepted and the scripts then refused.
- **Smaller fixes:** a warning when a custom folder name in the settings hides your own files, and clearer messages.

[Technical notes](version_history.md#v2310-rc8) · [what to check](upgrading.md)

## v2.31.0-rc7

2026-11-22. The seventh test release (pre-release) of v2.31.0; the last stable release is [v2.30.2](version_history.md#v2302).

- **Film scans:** VueScan's RGB + infrared scans no longer have their infrared taken for transparency (see-through copies, a white Explorer thumbnail), a grey colour profile is really tested before a lossy encode, and no copy is made of a SilverFast scan's infrared page. If you archived such scans before, [known issues](known_issues.md) shows how to fix them by hand.
- **Hardening of the deletes:** the JPEG recovery deletes an archive only when the JPEG matched its checksum; a 16-bit PNG export keeps a master that carries its TIFF's own tags, and a decode to TIFF keeps a JPEG archive; `--provenance adopt` no longer takes a burst frame of the same name for the archived photo; the toolkit's own JPEG exports are not archived as photos.
- **Auto mode:** the documented `--sync` resume of a folder of JPEGs and their archives runs, and "convert to sRGB" converts the JPEG archives too.
- **Smaller fixes:** `--repair-jbrd` checks its "OK" against the checksums, and a few edge cases.

[Technical notes](version_history.md#v2310-rc7) · [what to check](upgrading.md)

## v2.31.0-rc6

2026-11-22. The sixth test release (pre-release) of v2.31.0; the last stable release is [v2.30.2](version_history.md#v2302).

- **A fix for rc5:** the JXL of page 1 and after of a multi-page TIFF (a camera TIFF's thumbnail page, for example) could come out with a wrong EXIF orientation ("Rotate 180", or the first page's). If you archived multi-page TIFFs with rc5, [known issues](known_issues.md) shows how to find those masters and redo them.
- **Manifests:** a "no" to deleting already-converted originals reaches every row; a row whose Source is missing (a drive not plugged in) is an error of its own and the other rows still run; two file rows that would write one output are caught before the run.
- **The wizard:** a setting changed in Settings reaches the next job of the same session; a preset keeps the export marker it ran with; a `--delete-source` typed in the expert flags gets the same checks as [D], before the confirmation.
- **Smaller fixes:** the transcoder's resized copies of scans with an infrared channel, the colours of some Explorer thumbnails of lossy scans, and a few wizard edge cases.
- **Faster:** a plain JXL → JXL recompression now shares the cores among its encodes too (40 masters with 8 workers: 23.3 → 19.7 s, the same files).

[Technical notes](version_history.md#v2310-rc6)

## v2.31.0-rc5

2026-11-22. The fifth test release (pre-release) of v2.31.0; the last stable release is [v2.30.2](version_history.md#v2302).

- **Safer deletes in a few unusual setups.** A colour-converted JPEG/PNG of a master (`--to-srgb`, `--icc-profile`) never deletes it, and a 16-bit PNG converted by an older version no longer passes for a copy of its master; a JPEG archive is never deleted by a decode of its pixels; the recompressor leaves alone a file whose encode record it could not read.
- **A failed check before a delete is an error:** the TIFF is kept, the JXL stays beside it as `<name>_jxlphoto-error.jxl`, and the next run encodes the TIFF again.
- **Ctrl+C finishes the files in progress**, deletes nothing after it and prints the summary, in every script; a second Ctrl+C stops at once.
- **The wizard remembers each task's own values:** an 8-bit PNG export no longer sets the bit depth of the next restore, nor the copies' folder that of the masters.
- **Faster, the same files:** cjxl's threads shared among the encodes running at once, and the Explorer thumbnail made from the image in memory instead of a second decode — archiving 37 varied exports with 8 workers 22.3 → 17.6 s, their sRGB copies 32.5 → 26.0 s, decoding them 13.5 → 11.8 s.
- Smaller fixes for film scans with an infrared channel, the EXIF of multi-page TIFFs, captions with `|`, private TIFF tags and a TIFF re-exported during its encode. What to check: [upgrading](upgrading.md); files older versions wrote: [known issues](known_issues.md).

[Technical notes](version_history.md#v2310-rc5)

## v2.31.0-rc4

2026-11-22. The fourth test release (pre-release) of v2.31.0; the last stable release is [v2.30.2](#v2302). Everything in [v2.31.0-rc3](#v2310-rc3) is in it.

- **Error messages say why, on one line.** When cjxl, djxl, ImageMagick or ExifTool fail, the log line now carries their whole explanation; it often started mid-sentence or with cjxl's version banner, the cause on the lines below.
- **A TMP of 261 characters or more is refused** at the start, with what to change: on Windows, a process with such a TMP hangs when it starts any program. Only a program that points TMP at a very deep folder could meet it. See [upgrading](upgrading.md).
- **`jxl_photo.py encode` and the other script commands start a little sooner** (35–40 ms a call).

[Technical notes](version_history.md#v2310-rc4)

## v2.31.0-rc3

2026-11-22. The third test release (pre-release) of v2.31.0; the last stable release is [v2.30.2](#v2302). Everything in [v2.31.0-rc2](#v2310-rc2) and [v2.31.0-rc1](#v2310-rc1) is in it.

- **Faster archiving, decoding and deleting.** Each script keeps one ExifTool open for its metadata work instead of starting one per step, and the decoder writes a TIFF's metadata in one pass instead of four. Against rc2, on copies of real photos: archiving TIFFs with every page checked 22 % faster, decoding masters 18 %, a run with `--delete-source` 21 %, resized copies 11 %. Pixels and metadata are unchanged, apart from the exact EXIF values below.
- **Exact EXIF values.** A few numbers were rounded on the way (a maximum aperture of f/2.83 became f/2.8, a phone's 6.62 mm focal length 6.6 mm); new files keep them exact. The files you have are fine and are not redone.
- **A temp folder with `%` in its name is refused** before the first file, with what to change: ExifTool reads `%` as a format code. See [upgrading](upgrading.md).
- **The failed files are listed again at the end** of a run with errors.
- **For programs: `--serve`.** The encoder, the decoder and the JPEG transcoder can stay open and convert files sent one per line, exactly as single calls (30 JPEGs: 4.8 s instead of 8.9). The wizard does not use it.
- **[Known issues](known_issues.md):** the bugs that changed files earlier versions wrote, how to find them and what to do — most need nothing.

[Technical notes](version_history.md#v2310-rc3)

## v2.31.0-rc2

2026-11-20. The second test release (pre-release) of v2.31.0; the last stable release is [v2.30.2](#v2302). Nothing to do when upgrading. Everything in [v2.31.0-rc1](#v2310-rc1) is in it.

- **sRGB copies are faster.** A colour-converted copy of a master (`--output-icc`, such as the sRGB copy) no longer goes through ImageMagick and a temporary image of up to 270 MB per photo: for the usual working spaces (sRGB, AdobeRGB, ProPhoto) the recompressor converts the colour itself, with the same math. On 60 photos: 8 % faster with the temp folder on a fast SSD, about a third faster on a slower one.
- **The copies are the same:** at most 1 level apart in 65 535, the same quality and size. Copies you already have are not redone. Other profiles, resized or sharpened copies keep ImageMagick; `FAST_COLOR_CONVERSION = False` uses it for everything.

[Technical notes](version_history.md#v2310-rc2)

## v2.31.0-rc1

2026-11-20. A test release (pre-release) of v2.31.0; the last stable release is [v2.30.2](#v2302).

- **`--verify-roundtrip` now also checks when nothing is deleted.** In a TIFF → JXL run without `--delete-source`, every page is decoded and compared with its TIFF page before it gets its final name; a page that does not match, or cannot be checked, gets no JXL and the run reports an error. Until now the flag checked only before a deletion and otherwise did nothing. [photo-backup](related_projects.md) uses it for every TIFF it keeps as JXL.
- **Nothing changes** for runs without the flag, for deleting runs, or for the wizard and its presets. A command line of your own that passes `--verify-roundtrip` without deleting now takes about a fifth longer on TIFFs and needs djxl: see [upgrading](upgrading.md).

## v2.30.2

2026-11-15. Everything in the two test releases, rc1 and rc2, plus one more saving in the decoder. Nothing to do when upgrading.

- **Copies and decodes take between half and a third of the time.** For a 45 MP photo: a resized JPEG copy 4.5 s instead of 14.1 s, an sRGB JXL copy 10.7 s instead of 20.2 s, decoding back to TIFF 5.6 s instead of 15.8 s. A run with nothing to do reads a few KB of each JXL instead of the whole file.
- **Far less written to the disk.** Archiving a 45 MP photo writes 79 MB instead of 520 MB, a resized JPEG copy 2.5 MB instead of 209 MB, decoding it back to TIFF 1.2 GB instead of 2.4 GB: the photo goes from one program to the next in memory instead of through a temporary image, and the master is written once.
- The files come out byte for byte the same. One fix: a resized black-and-white JPEG copy (the infrared page of a film scan) is now marked as a copy, so the next run no longer refuses it.

[Technical notes](version_history.md#v2302)

## v2.30.2-rc2

2026-11-14. The second test release (pre-release) of v2.30.2; the last stable release is [v2.30.1](#v2301). Nothing to do when upgrading. Everything in [v2.30.2-rc1](#v2302-rc1) is in it.

- **Copies and decodes are faster.** Making a smaller copy of a master (a resized JPEG, a resized JXL, a JXL converted to sRGB), decoding a master back to TIFF and checking a master before a TIFF is deleted no longer save the whole photo as a temporary image first (about 230 MB for a 45 MP photo): resized JPEGs took 91 s instead of 137 s on 99 photos, decoding to TIFF about half the time.
- Less written to the disk when archiving: a new 48 MB master costs about 100 MB of disk writes instead of 340 MB. A sync with nothing to do starts much sooner: the scripts read a few KB of each JXL instead of the whole file.
- The files come out byte for byte the same. One fix: a resized black-and-white JPEG copy (the infrared page of a film scan) is now marked as a copy, so the next run no longer refuses it.

[Technical notes](version_history.md#v2302-rc2)

## v2.30.2-rc1

2026-11-14. A test release (pre-release) of v2.30.2; the last stable release is [v2.30.1](#v2301). Nothing to do when upgrading.

- **Explorer thumbnails no longer write the whole photo to the temp folder.** The full-size image a 768 px thumbnail is made from now stays in memory; it used to be a temporary file of about 270 MB for a 45 MP photo, once per output. The thumbnails come out byte for byte the same.
- Much faster when the temp folder sits on a slow disk: six thumbnails took 7 s instead of 262 s on a SATA SSD that had slowed down to about 45 MB/s. On a fast drive the speed is the same, with about 270 MB less written to the SSD per photo.

[Technical notes](version_history.md#v2302-rc1)

## v2.30.1

2026-11-14. Everything in the two test releases, rc1 and rc2; the code is rc2's. Nothing to do when upgrading.

- **libjxl 0.13.0 supported** (and recommended: it carries security fixes). With it, a lossless JPEG → JXL archive is still rebuilt bit for bit by every libjxl since 0.11, and a lossy encode keeps an alpha channel with nothing in it. Masters, copies, sizes and quality are the same as with 0.12.0.
- The wizard's manifest check and delete preview read every option the run gets: a resize, the output folder name and the expert flags. A manifest whose resized, renamed JPEGs land on another row's JPEG is now refused before anything runs.
- A manifest row whose Source is a single file runs in mode 2 with an empty Destination (it used to fail).
- The file count and the manifest check of a JPEG ↔ JXL run are as fast as before v2.30.0. Closes edge cases in the delete preview and in the decoder's history entry.

[Technical notes](version_history.md#v2301)

## v2.30.1-rc2

2026-11-14. The second test release (pre-release) of v2.30.1; the last stable release is [v2.30.0](#v2300). Everything in v2.30.1-rc1, plus:

- **Tested with libjxl 0.13.0.** With it, a lossless JPEG → JXL archive is still rebuilt bit for bit by every libjxl since 0.11 (cjxl 0.13 would otherwise mark 4:4:4 and gray JPEGs in a way older versions rebuild wrong), and a lossy encode keeps an alpha channel with nothing in it (cjxl 0.13 would drop it). Same sizes; files made before need nothing.
- Masters, copies, sizes and quality are the same as with libjxl 0.12.0.

[Technical notes](version_history.md#v2301-rc2)

## v2.30.1-rc1

2026-11-13. A test release (pre-release) of v2.30.1; the last stable release is [v2.30.0](#v2300). Test releases are now named `-rc1`, `-rc2`…: that name is what the files converted with one record in their history.

- The wizard's manifest check and delete preview read every option the run gets: a resize, the output folder name and the expert flags. A manifest whose resized, renamed JPEGs land on another row's JPEG is now refused before anything runs.
- A manifest row whose Source is a single file runs in mode 2 with an empty Destination (it used to fail).
- The file count and the manifest check of a JPEG ↔ JXL run are as fast as before v2.30.0.
- Closes edge cases in the delete preview (a single file in modes 6/7) and in the decoder's history entry.

[Technical notes](version_history.md#v2301-rc1)

## v2.30.0

2026-11-13. The first stable release since v2.29.1; it includes the v2.30.0_beta1 pre-release.

- **Faster**: each file's metadata is written by one ExifTool process instead of several, and archiving a TIFF takes about half the time it did (decoding one back, 10–25% less).
- **Flags must be written in full**: a shortened flag such as `--work 4` is refused before anything runs. The wizard writes them in full; check your own `.bat` files ([upgrading](upgrading.md)).
- **Each output's history names the libjxl version that made it** (`… with libjxl 0.12.0`), next to the toolkit's version.
- The decoder and the JPEG transcoder, in modes 6/7 with an output folder, put their outputs next to the library's own export folder even when a folder like `Lightroom_Export` sits above it ([upgrading](upgrading.md)).
- Closes edge cases: a PNG named `.jpg` is refused by the lossless JPEG transcode; the wizard's delete preview and manifest check give the scripts' own answers; `--help` written to a file. `python jxl_photo.py encode|decode|recompress|transcode …` runs a script directly.

[Version history](version_history.md#v2300).

## v2.30.0_beta1

2026-11-13, pre-release; the last stable release is [v2.29.1](version_history.md#v2291).

- **Faster**: each file's metadata is written by one ExifTool process instead of several, and archiving a TIFF takes about half the time it did (decoding one back, 10–25% less).
- **Flags must be written in full**: a shortened flag such as `--work 4` is refused before anything runs. The wizard writes them in full; check your own `.bat` files ([upgrading](upgrading.md)).
- **Each output's history names the libjxl version that made it** (`… with libjxl 0.12.0`), next to the toolkit's version.
- A PNG saved with a `.jpg` name is no longer turned into a lossy JXL by the lossless JPEG transcode: it is an error, and the file stays.
- `python jxl_photo.py encode|decode|recompress|transcode …` runs a script directly, with the names of the Windows program.

[Version history](version_history.md#v2300_beta1).

## v2.29.1

2026-11-13. The first stable release since v2.28.0; it includes the v2.29.0_beta1 pre-release.

- **A release is now six files that go together**: the five scripts and `jxl_photo_common.py`, which holds the code they share. Keep them in one folder ([upgrading](upgrading.md)); a script copied on its own stops with a line that says so. The Windows program already carries all of them.
- **Yes/no questions in the wizard read the answer the same way on both screens**: `y`/`yes`/`s`/`sim` and `n`/`no`/`nao`/`não`, `Enter` for the default, and anything else asks again (the plain screen took an answer that did not start with `n` as a yes).
- **The log file now holds the scripts' detail lines** (`DEBUG`: why a delete gate kept a file, which ICC profile was used); the console shows what it always did.
- The code behind the delete gates and the start of each run was reorganized and is now tested directly; same command lines, settings and files written.

[Version history](version_history.md#v2291).

## v2.29.0_beta1

2026-11-12, pre-release. Nothing changes in what the scripts do with your photos; the last stable release is [v2.28.0](version_history.md#v2280).

- **A release is now six files that go together**: the five scripts and `jxl_photo_common.py`, which holds the code they share. Keep them in one folder ([upgrading](upgrading.md)); a script copied on its own stops with a line that says so. The Windows program already carries all of them.
- Same command lines, same settings, same files written.

[Version history](version_history.md#v2290_beta1).

## v2.28.0

2026-11-11. Small fixes to what a master and its copies carry; most people have nothing to do ([upgrading](upgrading.md)).

- **A TIFF's small Photoshop resource block comes back** in the decoded TIFF, like the IPTC block; a large one (a Lightroom preview) is still left out, and the run says so.
- **JPEG and PNG copies are lighter**: they no longer carry the markers only a TIFF decode uses, and no copy is made of a camera TIFF's own 160 px thumbnail page.
- **Resized copies work in a folder named like `100%off`**, where ImageMagick misread the name.

[Version history](version_history.md#v2280).

## v2.27.1

2026-11-11. Hardening that closes an edge case of the lossy JPEG → JXL conversion; the lossless transcode, the default for JPEGs, is unchanged.

- **A lossy JPEG → JXL keeps a JPEG that has an HDR gain map** (Ultra HDR photos from recent phones): the lossy JXL holds the standard picture only, so `--delete-source` no longer deletes such a JPEG, and the run names each one. The lossless transcode keeps the whole file ([upgrading](upgrading.md)).
- **A JPEG whose maker notes exiftool cannot rewrite** names the way out (`--force-transcode`) for more of exiftool's wordings.

[Version history](version_history.md#v2271).

## v2.27.0

2026-11-11. Two additions for TIFF archives and one fix; most people have nothing to do.

- **A TIFF's IPTC data reaches the master**: the fields are copied into the XMP where the XMP lacks them, and the decoder writes the IPTC block back byte for byte. A SilverFast scan whose capture date lived only in the IPTC keeps it. Exports from Capture One or Lightroom already carry the same data in their XMP.
- **The encoder's sync compares the content, not only the date**: a TIFF with a newer date but the same bytes (a backup restored, a folder copied) is skipped. `--overwrite` remakes a master on purpose ([upgrading](upgrading.md)).
- **A lossy JPEG → JXL of a JPEG with a broken thumbnail IFD converts** instead of ending in an error.

[Version history](version_history.md#v2270).

## v2.26.1

2026-11-10. Hardening that closes edge cases; nothing to do when upgrading.

- **A JXL made from a rotated JPEG is shown the right way up even without `jxlinfo`**: the scripts read the orientation from the file's header themselves.
- **PNGs and turned-back JPEGs keep the camera's `InteropIndex`** (the DCF colour-space tag), and a JXL → JPEG run calls exiftool once less per file.

[Version history](version_history.md#v2261).

## v2.26.0

2026-11-10. One new behaviour and the fixes left open after v2.25.3.

- **A JPEG made from the JXL of a rotated JPEG comes back as the camera wrote it**: the stored pixels and the original EXIF Orientation (it shows the same way up). `--jpeg-orientation upright` or `JPEG_ORIENTATION` keeps v2.25.3's upright JPEG; PNG and TIFF stay upright ([upgrading](upgrading.md)).
- **JXL → PNG of camera JPEGs, and resizing or colour-converting a source with the standard sRGB profile** (camera and phone JPEGs, sRGB TIFF masters), work instead of ending in an error. Nothing to do.
- The decoder's new `--exiftool-ignore-minor`, off by default, for the rare JXL whose maker notes exiftool cannot read; the end of a run lists such files. `jxlinfo` is now part of the dependency check.

[Version history](version_history.md#v2260).

## v2.25.3

2026-11-10. Fixes from a bug sweep; most close rare cases.

- **A JXL made from a rotated JPEG decodes upright** to JPEG, PNG or TIFF, and its recompressed copies too: the EXIF Orientation is set to 1, since the pixels are already turned. Uses `jxlinfo`, which comes with cjxl/djxl.
- **`--delete-source` keeps what a JXL cannot hold**: a TIFF with Photoshop layers, and a float or animated JXL decoded to TIFF/PNG. A 10/12-bit TIFF is refused instead of archived 16 times darker.
- **A move out of staging that fails is an error** (exit code 1), not a success with the old file in place.
- The wizard follows the recompressor's own `ON_DOWNGRADE`/`ON_REGENERATION`/`ON_SCAN`, and a preset without effort, quality or distance uses the script's setting. What changes on an existing command line: [upgrading](upgrading.md).

[Version history](version_history.md#v2253).

## v2.25.2

2026-11-10. Hardening that closes edge cases.

- **Two runs started at the same time never write over each other's output**; a lossy JXL → JPEG/PNG `--sync` leaves a same-named camera JPEG/PNG alone ([upgrading](upgrading.md)); every script flushes each output to the disk before deleting the source.

[Version history](version_history.md#v2252).

## v2.25.1

2026-11-08. Small fixes; nothing to do when upgrading.

- **The new-release notice reaches you even when you close the window after a job**: the check runs in the background and keeps its answer, so the next start shows it (with the day it was checked). `D` in the menu now checks for a new release too.
- **A `TEMP_DIR` that does not exist yet** is created before the JPEG transcoder starts, like the other scripts already did; a dry run says the folder is missing instead of failing its reads.

[Version history](version_history.md#v2251).

## v2.25.0

- **The TIFF's byte order is kept**: a big-endian TIFF (SilverFast scans,
  some Mac programs) gives a big-endian master and decodes back to a
  big-endian TIFF, and every copy keeps its master's order. Only how the EXIF
  numbers are stored changes, not their values; little-endian TIFFs (Capture
  One, Lightroom) behave as before.
- **A new JPEG quality redoes the JPEG copies** on the next sync, like a new
  size or sharpening. JPEGs made before are kept; run once with
  `--overwrite` to redo them ([Upgrading](upgrading.md#v2250-the-tiffs-byte-order-is-kept-a-new-jpeg-quality-redoes-the-jpeg-copies)).

[Version history](version_history.md#v2250).

## v2.24.0

- **The cjxl record no longer shows as the photo's Title** in Windows
  Explorer: it is kept in the file's XMP History, and your caption stays your
  own. `--encode-tag comment` shows it in Explorer's Comments,
  `--encode-tag title` keeps the old behaviour. Older files are read as they
  are ([Upgrading](upgrading.md#v2240-8-bit-tiffs-are-archived-lossless-at-d01-and-below-the-encode-record-leaves-the-title)).
- **8-bit TIFFs are archived lossless at `d=0.1` and below**: lossless is
  small for them (43 MB for 45 MP), and `d=0.05` would come out larger.
  `--eight-bit-distance same` keeps the old behaviour
  ([Upgrading](upgrading.md#v2240-8-bit-tiffs-are-archived-lossless-at-d01-and-below-the-encode-record-leaves-the-title)).
- **The wizard shows the typical file size next to every distance** (45, 24
  and 12 MP), and "your distance" shows them all, from 0 to 25.
- `d=0.7` (keeps the grain texture) in both distance lists, `d=5` for small
  copies; shorter names and lighter notes. The menu also says when
  [jxl-thumb](https://github.com/rsilvabr/jxl-thumb) has a newer release.

[Version history](version_history.md#v2240).

## v2.23.0

- **Derivatives (sRGB, resized) and JXL -> TIFF are about 35-40% faster**: a
  temp file in the pipeline is no longer compressed. Same pixels.
- **`--export-jpeg-folder`** names the folder a JXL -> JPEG/PNG run of modes
  6/7 writes (e.g. `JPG_mobile`); the wizard and the manifests use it too.
- **The wizard reads better**: choices, lists and the review in tables, one
  name per mode everywhere, actions grouped by what they do, a blank line
  before every question.
- The update check never makes the menu wait; jxl-thumb is recommended when
  Microsoft's extension makes the thumbnails; both reminders can be turned
  off in Settings.

[Version history](version_history.md#v2230).

## v2.22.1–v2.22.5

2026-11-04. Every wizard question goes through one question layer. Distances up to 25 (cjxl's own limit) are accepted, not only up to 15. The wizard names each distance it offers: for masters (lossless,
finest lossy, near-lossless, high-quality lossy, visually lossless for
viewing) and for smaller copies (cjxl's recommended 0.5 to 3). The review
screen shows the distance film scans get, right below the run's. Enter still
takes your default distance. [Version history](version_history.md#v2225).

## v2.22.0

The wizard is organised by task, and every option is within reach.

- **A New job asks what to do, where and how**, then shows one review screen with every option and where its value came from: `[r]` runs it, `[d]` runs it dry first, `[a]` shows all the options — including the ones the wizard never asked about (`--buffering`, `--restamp-then-sync`, …). The menu numbers changed ([Upgrading](upgrading.md#v2220-a-jxl--jpeg-never-deletes-the-jxl-modes-67-anchor-below-the-input-and-leave-derivatives-out)); presets and the last job carry over by themselves.
- **New menus** for renamed or moved folders, the ICC test cache and the scripts' own settings (changed without editing the scripts).
- **A JXL → JPEG (or 8-bit PNG) never deletes the JXL**; modes 6/7 anchor on the `_EXPORT` below the input and leave derivatives out.
- The menu says when a newer release is out (checked at most once a day).

Full notes: [version history](version_history.md#v2220).

# Modes: where a script looks and where it writes

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

*In the window, [Convert](window_convert.md#where-the-new-files-go) begins with a way of its own: a new folder beside the photos, with the same folders inside. The modes 0 to 8 stand behind* Other ways. *The menu, the scripts, and the presets you run in [Sync](window_sync.md#presets-you-already-have) use the modes only. A line of a [list](window_lists.md) can have either.*

![One folder with four TIFFs, and where the new files go: with Convert in the window, and with each of the modes 0 to 8](images/where_files_go.png)

## In the window

| In Convert, under *Other ways (modes 0 to 8)* | Mode |
|---|---|
| **Next to each photo**, *this folder only* / *with subfolders* | `0` / `8` |
| **In a subfolder, with the photos**, *this folder only* / *in each folder* | `1` / `3` |
| **All in one folder** | `2` |
| **In a folder beside each folder**, *renamed* / *fixed name* | `4` / `5` |
| **Inside the export folders**, *from all* / *from one only* | `6` / `7` |

The window asks the scripts where each photo goes, so the files land where a run with that mode puts them. Two things differ: Convert never replaces a file, whatever the mode, and it does not offer a mode where the new file would take an original's place or name. That is `0`, `4` and `8` for TIFFs that come back; `0` and `8` for JPEG XL copies, for JPEG copies of JPEGs, and for PNG copies of PNGs.

## In the menu and the scripts

All four conversion scripts and the wizard share the same nine modes, 0 to 8. A mode answers two questions: which files does the run take, and in which folder does each output go. The mode is `--mode N` on the command line (default: `0`; the transcoder's default is its `TRANSCODE_DEFAULT_MODE` and `CONVERT_DEFAULT_MODE` settings, both `0`) and a list in the wizard's New job.

Whatever the mode, nothing is deleted unless you also give `--delete-source`, and `--dry-run` prints every output path before a file is written. Run it first on a new layout: [the encoder, decoder, transcoder and recompressor](README_jxl_tiff_encoder.md#output-modes) all print one `DRY` line per file.

## The modes at a glance

The examples use one small tree, TIFFs going to JXL. The other scripts do the same with their own file types and folder names (next section).

```
Trip\                      <- the input folder
├── top.tif
├── TIFF\
│   ├── a.tif
│   └── deep\c.tif
└── _EXPORT\
    └── TIFF16\d.tif
```

| Mode | Wizard name | Looks at | Writes to | Example |
|---|---|---|---|---|
| `0` | In-place | The input folder only (no subfolders). A file or a folder | Next to the source, or into the output folder when you give one | `top.tif` gives `Trip\top.jxl` |
| `1` | Subfolder | The input folder only. A file or a folder | A named subfolder of the source's folder | `Trip\converted_jxl\top.jxl` |
| `2` | Flat → one output folder | Every subfolder. A folder (a single file works too) | One folder, no subfolders: the output folder you give, else the input folder | `Trip\top.jxl`, `Trip\a.jxl`, `Trip\c.jxl`, `Trip\d.jxl` |
| `3` | Recursive subfolders | Every subfolder | A named subfolder inside each source's own folder | `Trip\TIFF\deep\JXL_16bits\c.jxl` |
| `4` | Folder rename (suffix swap) | Every subfolder | A sibling of the source's folder, named like it with one word swapped | `Trip\TIFF\a.tif` gives `Trip\JXL\a.jxl` |
| `5` | Sibling folder | Every subfolder | A named folder next to the source's folder | `Trip\TIFF\deep\c.tif` gives `Trip\TIFF\JXL_16bits\c.jxl` |
| `6` | Marker _EXPORT (full) | Only inside folders whose name starts or ends with the export marker (default: `_EXPORT`) | A named folder under the marker | `Trip\_EXPORT\16B_JXL\d.jxl`; `top.tif` and `a.tif` are not taken |
| `7` | Marker _EXPORT (one subfolder) | Like 6, restricted to one subfolder of the marker (`--export-subfolder`) | The same folder as mode 6 | `--export-subfolder TIFF16` takes `d.tif` only |
| `8` | In-place recursive | Every subfolder. A file or a folder | Next to each source | `Trip\TIFF\deep\c.jxl` |

How the modes treat the folder tree:

- **Modes 0 and 1 are flat.** They never go into a subfolder. Pointed at `Trip`, they take `top.tif` and nothing else.
- **Mode 2 flattens.** Two sources with the same name in different folders land on the same output: see [two files on one output](#two-files-on-one-output). [`--keep-folders`](#keeping-the-subfolders-in-mode-2) keeps the subfolders instead.
- **Mode 4 swaps a word.** The word is a whole token of the folder's name, bounded by `_`, `-`, a space or the ends of the name, matched without regard to case, first occurrence only (`Export_TIFF` becomes `Export_JXL`; `TIFF16` holds no token). A folder with no such token gets the word appended: `deep` becomes `deep_JXL`, with a warning.
- **A source in the input folder itself leaves the tree in modes 4 and 5.** `top.tif` in mode 4 goes to `Trip_JXL\` and in mode 5 to a `JXL_16bits\` folder beside `Trip`; the log warns `Output outside input tree`. Point the run at the folder that holds the subfolders when that matters.
- **Modes 6 and 7 drop the first folder below the marker** and keep the deeper ones: `_EXPORT\Print\sub\e.tif` becomes `_EXPORT\16B_JXL\sub\e.jxl`. A file directly in `_EXPORT` goes straight in `16B_JXL`.
- **Mode 7 with an empty subfolder is mode 6.** The wizard asks for the subfolder name; a command line gives it with `--export-subfolder` (the match is not case-sensitive).
- **The output folder argument** is read by modes 0 and 2. Modes 3 to 8 build their own folders and ignore it; mode 1 ignores it with a warning.
- **The recompressor's modes 0 and 8 replace the files.** Without an output folder, mode 0 puts the new JXL over the old one, and so does mode 8; both ask for the confirmation first. Copies go to the other modes: [recompress an archive smaller](guide_copies.md#recompress-an-archive-smaller).

## Folder names per script

One row per mode, one column per script and direction. The names are settings at the top of each script (the settings file can change most of them): [where outputs go](settings.md#where-outputs-go).

| Mode | Encoder (TIFF → JXL) | Decoder (JXL → TIFF) | Transcoder, JPEG → JXL | Transcoder, JXL → JPEG or PNG | Recompressor (JXL → JXL) |
|---|---|---|---|---|---|
| `0` | next to the source | next to the source | next to the source | next to the source | replaces the source, or the output folder you give |
| `1` | `converted_jxl` | `converted_tiff` | `converted_jxl` | `recovered_jpeg` | `recompressed_jxl` |
| `2` | the output folder, else the input folder | the output folder, else the input folder | the output folder, else the input folder | the output folder, else the input folder | the output folder, else `recompressed_jxl` in the input folder |
| `3` | `JXL_16bits` in each folder | `TIFF_16bits` in each folder | `converted_jxl` in each folder | `recovered_jpeg` in each folder | `JXL_recompressed` in each folder |
| `4` | `TIFF` → `JXL` | `JXL` → `TIFF` | `JPEG` → `JXL` | `JXL` → `JPEG_recovered` | `JXL` → `JXL_small` |
| `5` | `JXL_16bits` | `TIFF_16bits` | `JXL_jpeg` | `JPEG_recovered` | `JXL_recompressed` |
| `6`, `7` | `16B_JXL` | `16B_TIFF` | `JXL_jpeg` | `JPEG_recovered` | `16B_JXL_small` |
| `8` | next to the source | next to the source | next to the source | next to the source | replaces the source |

Notes on the table:

- A mode 4 name with no token takes `_` plus the replacement word: the recompressor's is `_JXL_small`, the transcoder's JXL → JPEG `_JPEG_recovered`.
- **The transcoder has two paths.** The lossless one (a JPEG to a JXL that rebuilds it bit for bit, and back) and the lossy convert path (`--force-convert`, a PNG, a JXL with no JPEG inside) use the same folders in modes 1 and 3. `--output-name NAME` (default: the setting `CONVERT_OUTPUT_FOLDER`, empty, which means the direction's own folder in the table) names that folder instead, but only on the convert path: a lossless run ignores it. The name is taken as typed: `--output-name converted` writes to a folder called `converted`.
- **`--output-suffix SUFFIX` is a folder suffix, not a file suffix.** In mode 2 of the convert path it puts the outputs of each folder in a sibling folder named `<folder><suffix>`; without it (default: empty) mode 2 writes flat. Mode 1 does not read it.
- **A single file in mode 2:** the encoder and the recompressor write to a `converted_jxl` or `recompressed_jxl` folder beside it; the decoder and the transcoder write next to it.

## Modes 6 and 7

Modes 6 and 7 take only the files inside folders named like the export marker (default: `_EXPORT`, `--export-marker`). Everything outside is left alone, and the marker matches a folder name that starts or ends with it, without regard to case: `_EXPORT`, `_export_old` and `Lightroom_Export` all count.

```
Trip\
├── top.tif                  not taken (outside the marker)
├── TIFF\a.tif               not taken
└── _EXPORT\
    ├── e.tif                taken: _EXPORT\16B_JXL\e.jxl
    ├── TIFF16\d.tif         taken: _EXPORT\16B_JXL\d.jxl
    └── Print\sub\f.tif      taken: _EXPORT\16B_JXL\sub\f.jxl   (mode 7 with --export-subfolder TIFF16: not taken)
```

The same layout in the other directions, each with its own output folder (the table above has the names):

```
Decoder        _EXPORT\JXL16\d.jxl       gives  _EXPORT\16B_TIFF\d.tif
Recompressor   _EXPORT\JXL16\d.jxl       gives  _EXPORT\16B_JXL_small\d.jxl
Transcoder     _EXPORT\JPEG16\d.jpg      gives  _EXPORT\JXL_jpeg\d.jxl      (JPEG to JXL)
Transcoder     _EXPORT\JXL16\d.jxl       gives  _EXPORT\JPEG_recovered\d.jpg  (JXL to JPEG)
```

The output folder is a setting (`EXPORT_JXL_FOLDER`, `EXPORT_TIFF_FOLDER`, `EXPORT_JPEG_FOLDER`), and `--export-jxl-folder` or `--export-jpeg-folder` sets it for one run, so two presets can write two different sets of copies from the same masters:

```powershell
py jxl_recompressor.py "F:\2025 [FINAL]" --mode 7 --export-subfolder JXL16 --export-jxl-folder PHONE_COPIES --distance 1.5
```

**Which `_EXPORT` counts.** The first matching folder at or below the input folder; when there is none below it, the closest one above it (a run pointed at a folder inside `_EXPORT`). A library kept under a folder that also matches the marker, such as `Lightroom_Export`, anchors on the real `_EXPORT` below it. A run pointed at that folder itself anchors there, because the input folder counts: point it at the year or event folder inside. A relative input works too, from inside the export folder (`cd _EXPORT`, then `"TIFF16" --mode 6`).

**Links in the library** (junctions, symbolic links, a disk mounted in a folder; not the shortcuts Explorer makes, which are files and are never followed). Modes 6 and 7 go through no link by themselves, since v3.0.0-beta2. A run takes what it would take in the same library without its links, and names each link with the place it leads to:

- **It leads into the input folder,** such as `Best` to `Trip\_EXPORT\TIFF16`: nothing to do. A photo counts where it lies, once. So photos that lie in no export folder are not converted through a link that makes them seem to, such as `Fair\_EXPORT\TIFF16` to a store of TIFFs elsewhere in the library: put an ordinary folder there, or run the link itself.
- **It leads out of the input folder,** such as a year or `_EXPORT\TIFF16` on another disk: the photos behind it are counted and not converted. To convert them, run the link itself as a folder of its own: `"D:\Photos\2025\Fair\_EXPORT\TIFF16" --mode 6`. Give the link, not the place it leads to: the JXLs record the path, and the name `_EXPORT` may stand only in the link's. Such a run works in that folder as in any other: one that deletes its sources deletes them there.
- **The folder of results is a link** (`16B_JXL`), wherever it leads, or one in it: nothing is written behind a link, so the photos whose results would go there are not converted. In these modes that is not possible: put an ordinary folder there, or use another mode.
- **Nobody can tell where it leads,** because its disk is away, the folder is closed to you, or the library is on a share and the link leads to another disk of that server: it stays out.

A run that leaves photos out for one of the last three reasons ends with exit code 1, and its last lines say how many photos and which links. Whoever wants a link left out says so in the command line of each run, with `--link leave "<link>" "<where it leads>"`; the run then names it and ends with 0. (Where it leads to a whole disk, type the last backslash twice, `"H:\\"`, as the run prints it.) Many such answers go into a file, and `--links FILE` goes into each command line:

```json
{"answers": [
  {"what": "leave", "at": "D:\\Photos\\2019", "to": "H:\\Photos\\2019"}
]}
```

The menu and the window hand this file to every run in modes 6 and 7 when it lies beside the menu's settings under the name `.jxl_photo_links.json`; they do not ask about links. An answer holds for the link as it is: when it leads elsewhere, it is named again. Right before an original is deleted or a new file takes its place the scripts look once more whether a link stands in the way, and leave everything as it is if one does. The other modes go through junctions and mounted disks as before; a folder that is a symbolic link they do not enter, and they do not say so.

**What is left out below the marker.** A run never takes another tool's output as a source, because it would land on the master's own output:

- **The encoder** skips TIFFs in the decoder's output folders (`16B_TIFF`, `TIFF_16bits`, `converted_tiff`, and the names set in the decoder's settings), because a decoded TIFF encoded again is a lossy generation more. Mode 7 takes the one folder it was asked for; mode 6 skips them all. The log says `Ignored N TIFF(s) in decoder output folders`.
- **The decoder and the recompressor** skip the other scripts' JXL folders: the recompressor's own (`16B_JXL_small`, `recompressed_jxl`, `JXL_recompressed`, `JXL_small`, any folder ending in `_JXL_small`) and the transcoder's JPEG archives (`JXL_jpeg` and the names set in its settings). The folders the encoder writes masters to are never skipped (`16B_JXL`, `JXL_16bits`, `converted_jxl`), nor the folder mode 7 asks for. The log says `Ignored N JXL(s) in other tools' output folders`. The transcoder's decode is not filtered by folder: it is how a JPEG archive comes back.
- **Derivatives** (a file carrying `jxlphoto-derived`: a colour-converted, resized or sharpened copy) are left out by the decoder, the recompressor and the transcoder's JXL → JPEG in mode 6, and in mode 7 without a subfolder, wherever their folder is. A file whose mark cannot be read is kept. To process a derivative folder on purpose, use mode 7 with that folder as the subfolder. The bit-exact JPEG recovery is not touched: a lossless JPEG archive carries no mark.
- **The transcoder's JPEG and PNG encode** leaves out its own recovered JPEGs (`recovered_jpeg`, `JPEG_recovered`, a renamed `RECOVERED_JPEG_FOLDER` or `--output-name` in modes 1 and 3, the run's `--export-jpeg-folder` in modes 6 and 7, mode 4's `JPEG_recovered` token) and, in mode 6 and in mode 7 without a subfolder, any JPEG or PNG carrying `jxlphoto-derived`: a copy made from a master is not a photo to archive. Asking mode 7 for `JPEG_recovered` therefore writes nothing. A name taken from the settings never hides folders in the other modes. In your own `EXPORT_JPEG_FOLDER`, a file is left out as a recovered copy only when its bytes are the other file's or its MD5 is that JXL's line in `checksums.md5`; another photo with the same name stops the run (exit 2) so you can rename one. [The transcoder's rules](README_jxl_jpeg_transcoder.md).

## Keeping the subfolders in mode 2

`--keep-folders` (all four scripts) writes the same folders in another place:

```powershell
py jxl_tiff_encoder.py "D:\Photos\2025" "E:\Masters\2025" --mode 2 --keep-folders
```

`D:\Photos\2025\Trip\a.tif` gives `E:\Masters\2025\Trip\a.jxl`, and a file directly in the input folder goes directly into the output folder.

- **Refused at the start** (exit 2, a dry run too): in any other mode, without an output folder, and with a delete.
- **The output folder lies outside the input folder.** The input itself, a folder above it and one inside it are refused, also when only a junction in the input leads there, and so is an output folder with a junction in it that leads back into the input. Choose one beside the input: `D:\Photos\2025` and `D:\Photos\2025 - JXL`.
- **A file that is already there** follows the same rules as in mode 2 without the option.
- **A single file** goes directly into the output folder.
- **A renamed or moved subfolder** gets new outputs under its new name; the ones under the old name stay.

In a folder list it is the `KeepFolders` column ([the manifest](README_manifest.md#keepfolders--the-subfolders-stay-mode-2)); in the wizard, *Keep the subfolders* among all options (`[a]` in the review).

## Leaving folders out

`--exclude-folders "NAME;NAME"` (encoder and decoder only; default: the setting `EXCLUDE_FOLDERS`, which is empty) takes folder **names**, not paths: an entry holding `\` or `/` is refused at the start (exit 2).

- It matches a whole folder name, not part of one, without regard to case: `_EXPORT` never matches `My_EXPORT_photos`.
- It is judged **below the input folder**. The input folder's own name and its parents never exclude, so a run pointed at `_EXPORT` still processes it.
- The log says `Excluded N file(s) under: ...` whenever something was left out.
- It works in every mode, but modes 0 and 1 and a single file have nothing below the root to exclude. It bites in the recursive ones.

```powershell
# Everything under the root except the _EXPORT trees, next to each file
py jxl_tiff_encoder.py "F:\2024 [FINAL]" --mode 8 --exclude-folders _EXPORT
```

The setting `EXCLUDE_FOLDERS` at the top of the script, `("_EXPORT", "temp")`, does the same for every run without the flag ([settings](settings.md#where-outputs-go)). The flag takes its place, also when it is given empty: `--exclude-folders ""` leaves nothing out. In the wizard, the question *Folders to skip* asks for it; in a folder list it is the `ExcludeFolders` column ([the manifest](README_manifest.md)). The transcoder and the recompressor have no such flag; the folders they skip by name are in the section above.

### Folders and files of tiff-workflow

[tiff-workflow](related_projects.md#a-simpler-tiff-only-alternative) keeps each TIFF it made smaller in a folder `OLD_TIFFs` (or `OLD_TIFF`, `OLD_PADDED`) beside the new one, and a run of it that was ended can leave a file such as `photo.tif.1a2b3c4d_0123456789ab.tif`. They are no photos of their own, so these are passed over without a setting, since v3.0.0-beta2:

- TIFFs in such a folder below the input folder, and such unfinished files, in every mode;
- JXLs that were made of them, when copies are made (JXL to a smaller JXL, JPEG or PNG). The JXLs stay where they are.

The log says how many: `Passed over N file(s) of tiff-workflow`. To convert such a folder, give the folder itself as the input, or as the one subfolder of mode 7; or give one file. JXL → TIFF, the way back to a JPEG and the packing of JPEGs leave nothing out by these names.

## A single file as input

Give a file instead of a folder and the run takes that file, with these limits:

| Mode | A file as input |
|---|---|
| `0`, `1`, `2`, `8` | Works. Mode 2 without an output folder: see the notes under the folder names table |
| `3`, `4`, `5` | Works. The folder rules apply to the file's own folder: `TIFF\deep\c.tif` in mode 5 goes to `TIFF\JXL_16bits\c.jxl` |
| `6`, `7` | The encoder, the decoder and the transcoder refuse it (exit 2: *needs a DIRECTORY*, they scan a tree for the marker). The recompressor takes a file that sits inside a marker folder and writes it where a folder run would (`_EXPORT\JXL16\a.jxl` gives `_EXPORT\16B_JXL_small\a.jxl`); a file outside one leaves it nothing to do: `Nothing to process after folder-mode filtering`, a warning, exit 0 |

## Two files on one output

When two sources would write the same output file, the run stops before it writes anything: exit 2 and a list of the colliding sources, in all four scripts.

```
ERROR | Duplicate output destination: D:\Out\a.jxl
ERROR |     <- from: D:\Photos\Spring\a.tif
ERROR |     <- from: D:\Photos\Summer\a.tif
```

It comes with the modes that fold folders together: 2 always, 4 and 5 when two folders share a name, 6 and 7 because one folder level goes (`_EXPORT\Print\a.tif` and `_EXPORT\Web\a.tif` meet in `16B_JXL`; so do `X\X\a.tif` and `X\a.tif`). Rename one file, or pick a mode that keeps the folders (3 or 8). Do not split the run into the same folder: the second photo finds the name taken and is not archived. A folder list runs each row as its own process, so the wizard checks for collisions across the rows itself: [the manifest](README_manifest.md).

An output that is another file this run takes as a source also stops the run (`Output would overwrite another input` in the transcoder, `Output would overwrite another source of this run` in the recompressor, exit 2), for example an output folder inside the input folder, in a mode that writes there.

## Auto Mode

Two things carry this name. In the window, Convert uses the first one too: when it speaks for the export folders, one line proposes them.

- **In the wizard, `[A]` in the mode step** analyses the folder: how many files of the kind, how many folders, where the marker folders are. It recommends a mode with its reasons and a confidence, and offers `[Y]` use it, `[P]` write a folder list (a manifest CSV you can edit), `[V]` view that list or `[N]` choose yourself. For modes 6 and 7 it looks through no link: an export folder behind one is no row of the list, and the report names the link. It recommends mode 1 only when the folder has files of its own (modes 0 and 1 never look into subfolders), recommends a recursive mode when the files are only in subfolders, and never recommends mode 0 or 8 for JXL → JXL, which replace files. A run that finds no file of its kind ends with `Nothing to convert`. [The wizard](README_jxl_tools.md#new-job-menu-1).
- **In the transcoder, no flag at all** is auto-detection: a `.jpg` is transcoded to a JXL, a `.jxl` with a JPEG inside goes back to its JPEG bit for bit, a `.jxl` without one is converted to a new JPEG or PNG, a `.png` is converted to a JXL. A deleting folder run works in one direction only: add `--from-jxl` or `--decode` to decode JXLs. [The transcoder](README_jxl_jpeg_transcoder.md).

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

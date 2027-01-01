# JXL Photo

**English** · [Português](README.pt-BR.md) · [日本語](README.ja.md)

**Keep your photos in a fraction of the space, in high quality and 16-bit, ready even for heavy editing.** A Windows program that turns TIFFs and JPEGs into JPEG XL, and gives them back when you need them.

**You no longer have to choose between the headroom of a TIFF and the size of a JPEG** ([why](#why-jpeg-xl)). A 45-megapixel TIFF of 273 MB becomes 31 MB (distance 0.1) and keeps its 16 bits, its colour profile and its camera data. Even with this lossy compression, a difference is hard to find after heavy editing: [see for yourself](docs/distances.md). Lossless, with every pixel the same, it is still 37 % smaller: 173 MB.

**[Download and first start](#download-and-first-start)** · [Menu and scripts](docs/python.md) · [Find by task](docs/README.md#i-want-to) · [Two choices first](docs/two_choices.md) · [How your photos stay safe](docs/your_originals.md) · [For developers](docs/developers/README.md)

![The tabs Photos, Compare, Convert and Sync, one after the other, with a folder of 52 photos](docs/images/tour.webp)

*Photos* shows what you have. *Compare* shows what each quality costs. *Convert* makes the new files, or gives the old ones back. *Sync* keeps folders up to date, *Lists* puts several into one job, and *History* tells what was done. *Free up space* takes checked originals out of the library.

**This is a test version, v3.0.0-beta2.** Try it on copies of your photos first. The stable release, [v2.31.3](https://github.com/rsilvabr/jxl-photo/releases/tag/v2.31.3), has a text menu instead of a window.

| | |
|---|---|
| Runs on | Windows 11, 64-bit (10: not tried) |
| Price | Free (MIT license) |
| Installation | None: unzip and start |
| Languages | English, Portuguese, Japanese |

## Is it for you?

- **Yes**, if you export TIFFs from Capture One, Lightroom or another editor, scan film, or keep JPEGs, and want them to take less room.
- **Yes**, if you want light copies for the web and the phone as well.
- **Only JPEGs?** Without any loss they get 12 to 20 % smaller, and the same JPEG can come back at any time. [Where they open](#where-the-files-open)
- **Nothing runs by itself.** *Sync* looks and converts when you press its button.
- **No**, if you look for a RAW converter or a viewer. It takes no RAW files: it starts from what your editor exports.

## Your originals

**Converting, comparing and syncing only read your originals.** The new files go into a new folder beside yours, and a name that is already there is skipped, not replaced. When you export a TIFF again, *Sync* replaces its old JPEG XL file and the copies made from it. One tab, *Free up space*, can take originals out of your folders, only when you press its button: you can put them back, and deleting them is a second step, a week later. Everything runs on your computer; your photos are not sent anywhere.

What a new file keeps, how it is checked, how a photo comes back, and what is different with the menu and the scripts: [How your photos stay safe](docs/your_originals.md)

## Why JPEG XL

**The headroom of a TIFF, at the size of a JPEG.** A good JPEG is enough for many photos, but has 8 bits per colour, and you can't know which will need more: a smooth sky, a heavy edit. JPEG XL keeps a TIFF's 16 bits. You choose the quality with one number, the **distance**: how far the picture may be from the original. 0 is identical; even 0.05, the best lossy one, is usually smaller than a JPEG at quality 100.

[![Towers at sunrise: TIFF 144 MB, JPEG XL 7.6 MB, JPEG 14 MB](docs/images/one_photo_stops.webp)](docs/images/one_photo_stops.webp)

This photo compresses very well, as JPEG and JXL. On average, a JXL at distance 0.1 is 1/9 of an uncompressed TIFF and 2/3 of a JPEG 100. [More photos](docs/distances.md)

Typical sizes of 16-bit photos (MB):

| File | 45 MP | 24 MP | Good for |
|---|---|---|---|
| TIFF, uncompressed | 273 | 146 | |
| TIFF, ZIP | 255 | 139 | |
| JXL 0 | 173 | 89 | lossless: film scans, for example |
| JXL 0.05 | 42 | 21 | masters, extra caution |
| JXL 0.1 | 31 | 15 | masters: recommended |
| JXL 1 | 5.5 | 2.7 | copies to look at |

[Sizes and quality, with the tests](docs/why_jxl.md)

## What it does

- **Much smaller files that you can still edit hard.** A **master** is the file you keep as the best version of a photo.
- **You see it before you convert.** *Compare* shows the original and the result close up, on your own photo, or several qualities. One button makes both two stops brighter, another lifts the shadows by up to three stops: see for yourself whether the quality holds in a heavy edit. [Compare](docs/window_compare.md)
- **The colours and the camera data stay:** the colour profile of your TIFF, also an unusual one, and camera, lens, date, GPS, keywords, rating, captions. If a photo has something the new file cannot hold, it is listed, never dropped in silence.
- **Masters are checked:** each one made from a TIFF is opened again and compared with it, and a JPEG is unpacked and compared byte for byte.
- **The TIFF comes back when you need it,** in its own colour profile and bit depth.
- **JPEGs get 12 to 20 % smaller, and the same JPEG comes back,** byte for byte.
- **A whole library stays up to date.** Choose a folder once; *Sync* makes only what is new or was exported again. [Sync](docs/window_sync.md)
- **Copies for the web and the phone:** sRGB, resized and sharpened, as JPEG or JPEG XL. [Convert](docs/window_convert.md)
- **Film scans that it recognises are kept without loss.** *Photos* says how many it found. [Why](docs/film_scans.md)

![Compare at 200 %: the eye of a tree frog, the original on the left, distance 0.1 on the right, 254 MB against 22 MB](docs/images/split.jpg)

*Compare* at 200 %: the original, 254 MB, and distance 0.1, 22 MB.

## Download and first start

1. Download **`jxl-photo-3.0.0-beta2-windows-x64.zip`** from the [release page](https://github.com/rsilvabr/jxl-photo/releases/tag/v3.0.0-beta2).
2. Right-click the zip and choose **Extract All**. Pick a place of your own, such as `D:\Programs`. The program does not start from inside the zip.
3. Open the new folder `jxl-photo` there and double-click **`jxl-photo`**.
4. Drop a folder with a few copies of your photos on the window. Then follow [your first conversion](docs/start.md).

**If a blue page says "Windows protected your PC":** Windows shows it for downloaded programs it does not know. This one has no digital signature yet (it is being prepared). Click **More info**, then **Run anyway**. If there is no such button, or you would rather check the file first: [more](docs/window.md#windows-protected-your-pc).

To remove the program, delete its folder ([what else it leaves](docs/window.md#remove-the-program)).

## Where the files open

JPEG XL is still new, so try one file in your own programs first.

| Program | JPEG XL files |
|---|---|
| **IrfanView** | Yes, with its JPEG XL plugin. It also shows the camera data |
| **XnView MP** | Yes |
| **Windows Explorer** | Thumbnails (the small pictures in a folder) need a helper. One comes in the zip, [jxl-thumb](https://github.com/rsilvabr/jxl-thumb): turn it on in *Settings*, *Programs* |
| **Lightroom Classic** | Yes: JPEG XL is among [the formats Adobe supports](https://helpx.adobe.com/lightroom-classic/help/supported-file-formats.html) |
| **Capture One** | Not yet: tried with 16.9.2 (December 2026). Use *Get the TIFF back* |
| **Phones** | iPhones read it since iOS 17. On Android it depends on the app |

For anything else, *Convert* also makes ordinary JPEGs, and *Get the TIFF back* makes a TIFF for your editor. If a photo looks wrong in a viewer: [what to do](docs/troubleshooting.md#viewers).

## What's new

v3.0.0-beta2: several qualities side by side, Japanese, renamed folders known again, *Care of the archive*. Used *Free up space* in beta 1? [Read this](docs/known_issues.md#after-free-up-space-and-a-new-name-for-the-folder-an-edited-photo-could-replace-the-originals-jxl--v300-beta1). [All changes](docs/whats_new.md)

## Documentation

New here? Start with **[your first conversion](docs/start.md)**: you need no other page, and [two choices](docs/two_choices.md) are worth two minutes. Looking for one thing? [Find by task](docs/README.md#i-want-to).

| Page | What it is about |
|---|---|
| [Your first conversion](docs/start.md) | Ten minutes with copies of a few photos, step by step |
| [Two choices before you convert](docs/two_choices.md) | What to export, and which distance: the answer, and why, in three pictures |
| [How your photos stay safe](docs/your_originals.md) | What is read and what is written, how each file is checked, the way back, when originals may go |
| [When something goes wrong](docs/troubleshooting.md) | It does not start, photos on the list at the end, a full drive, a photo that looks wrong elsewhere |
| [The window](docs/window.md), tab by tab: [Compare](docs/window_compare.md) · [Convert](docs/window_convert.md) · [Sync](docs/window_sync.md) · [Lists](docs/window_lists.md) · [Free up space](docs/window_free_space.md) | To look something up: every choice of every tab |
| [Film scans](docs/film_scans.md) | Why they are kept without loss, shown on a negative |
| [Sizes and quality](docs/why_jxl.md), also [in pictures](docs/distances.md) | How large the files get, how good they stay, which distance to take |
| [What's new](docs/whats_new.md) · [Related programs](docs/related_projects.md) | Each release in a few lines · Thumbnails in Explorer, the backup script, the program for those who stay with TIFF |

**The menu, the scripts, Python and scheduled runs** do more than the window and have [their own pages](docs/python.md#documentation). If you used them in an earlier version: [known issues](docs/known_issues.md) names the faults that changed files, and what to do.

**For the curious:** [how it works inside](docs/README.md#you-want-to-know-how-it-works-or-what-happened), [every field that is written into a file](docs/metadata_written.md), and [the map of all pages](docs/README.md).

JXL Photo is used on its author's own archive of about 9,000 photos. The TIFFs are still there: the JPEG XL files serve as the copy that goes onto other disks. Please try it on a few copies first. If something goes wrong or a sentence is unclear, [open an issue](https://github.com/rsilvabr/jxl-photo/issues): that is what a test version is for.

## License

MIT for JXL Photo: the program, the scripts and the texts. The programs in the zip have their own licenses, in its `licenses` folder.

**The photos are not part of it.** All photos shown here are my own, © rsilvabr, all rights reserved. Please ask before you use them anywhere else. You may show the pictures of the program as they are, with the photos in them, when you write or speak about JXL Photo.

## Acknowledgments

- [libjxl](https://github.com/libjxl/libjxl) for JPEG XL
- [ExifTool](https://exiftool.org) by Phil Harvey for the metadata
- [ImageMagick](https://imagemagick.org) for colour conversion and resizing
- [tifffile](https://github.com/cgohlke/tifffile) and [imagecodecs](https://github.com/cgohlke/imagecodecs) by Christoph Gohlke for reading and writing TIFFs
- [Claude](https://www.anthropic.com/claude) (Anthropic), among other AI tools, for code assistance, reviews and technical discussion

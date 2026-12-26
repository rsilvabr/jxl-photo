# JXL Photo

**Keep your photos in a fraction of the space, still ready to edit.** A Windows program with a graphical interface (GUI) that turns TIFFs and JPEGs into JPEG XL, and gives them back when you need them.

A 45-megapixel TIFF of 273 MB becomes a master of 31 MB that keeps its 16 bits, its ICC colour profile and its metadata. It is lossy, but the difference is hard to find even after heavy editing. If you want no loss at all, it is 173 MB, and every pixel is the same.

**[Download and first start](#download-and-first-start)** · [Features](#features) · [Is it for you?](#is-it-for-you) · [The guide to the window](docs/window.md)

![The tabs Photos, Compare, Convert and Sync, one after the other, with a folder of 52 photos](docs/images/tour.webp)

*Photos* shows what you have. *Compare* shows what each quality costs. *Convert* makes the new files, or gives the old ones back. *Sync* keeps folders up to date, *Lists* puts several into one job, and *History* tells what was done. *Free up space* takes checked originals out of the library, if you want that. [The window, tab by tab](docs/window.md)

**This is a test version, v3.0.0-beta1.** The current stable release is [v2.31.3](https://github.com/rsilvabr/jxl-photo/releases/tag/v2.31.3). It has a text menu instead of a window, and also comes [as a program that needs no Python](https://github.com/rsilvabr/jxl-photo-exe/releases/latest).

**Converting, comparing and syncing only read your originals.** One tab, *Free up space*, can take them out of the library, only when you press its button. [What happens to your originals](#what-happens-to-your-originals)

## Features

- **Much smaller masters that you can still edit hard.** At distance 0.1, a 16-bit TIFF shrinks to about a ninth. With shadows and blacks at +100 in Capture One, and again with the photo two stops brighter, its grain matched the lossless file's at 100 % ([the test](docs/file_sizes.md#after-heavy-editing-stress-test)). Distance 0 keeps every pixel and is still about 40 % smaller. [Sizes](docs/file_sizes.md)
- **You see it before you convert.** *Compare* shows the original and the result close up, on your own photo, and finds the place where a difference is easiest to see. [Compare](docs/window_compare.md)
- **The colours stay right, with exotic ICC profiles too.** ProPhoto RGB, Adobe RGB, Display P3, eciRGB v2, LargeRGB, a monitor's own profile, or the one of an Epson film scanner: the ICC profile of your TIFF is kept byte for byte, and comes back with it. Copies for the web are converted to sRGB, so they look right there. [Colour profiles](docs/jxl_color_internals.md)
- **The metadata comes along:** camera, lens, date, GPS, keywords, rating, captions, the maker's own notes, a film scanner's settings. If a photo has something the new file cannot hold, it is listed, never dropped in silence.
- **Every master is checked:** opened again and compared with its original.
- **The TIFF comes back when you need it,** in its own colour profile and bit depth.
- **JPEGs get some 12 to 20 % smaller, and the same JPEG comes back,** byte for byte.
- **A whole library stays up to date.** Choose a folder once, or many in a list. Press a button in *Sync*, and it makes only what is new or was exported again. [Sync](docs/window_sync.md)
- **Copies for the web and the phone:** sRGB, resized and sharpened, as JPEG or JPEG XL.
- **The new files go where you want them:** into a new folder, beside each photo, or into your export folders. You see it on your own folders first. [Where](docs/window_convert.md#where-the-new-files-go)
- **Film scans are recognised and kept without loss** automatically, the infrared page too. [Why](docs/film_scans.md)
- **It is fast, and you set the pace.** 25 checked masters of 45 megapixels a minute on a 16-core computer. *Light*, *Normal* or *Maximum*, even while it runs. [Speed](docs/performance.md)

**More:** [what does not come along, and what to know before an archive](docs/window.md#before-you-trust-it-with-an-archive) · [how the check works](docs/window_convert.md#masters-to-keep). For the technically curious: [every tag that is written](docs/metadata_written.md).

### See for yourself what is lost

![Compare at 200 %: the eye of a tree frog, the original on the left, distance 0.1 on the right, 254 MB against 22 MB](docs/images/split.jpg)

This is *Compare*, in the program: the eye of a tree frog at 200 %. On the left is the original, 254 MB; on the right the result at distance 0.1, 22 MB. Drag the line, or switch to *Hold* and press the mouse button to see the original in place of the result. **To test it as an edit would, press *+2 stops* or *Shadows*:** both sides get brighter in the same way, and what the compression did in the dark parts comes out. [More about Compare](docs/window_compare.md)

## Why JPEG XL

**JPEG XL makes small files that keep the 16 bits per colour of a TIFF.** A TIFF keeps them and is large. A JPEG is small and keeps only 8, which can show when you edit it again.

You choose the quality with one number, the **distance**: how far the picture may be from the original. 0 is identical. The lower the number, the closer to the original, and the larger the file. A **master** is the file you keep as the best version of a photo, and make copies from.

Typical sizes of a 45-megapixel photo, measured on 10 to 20 photos:

| File | Size | Good for |
|---|---|---|
| 16-bit TIFF | 273 MB | |
| JPEG XL, distance 0 | 173 MB | identical, every pixel: film scans |
| JPEG XL, distance 0.05 | 42 MB | masters, with extra caution |
| JPEG XL, distance 0.1 | 31 MB | masters: the recommendation |
| JPEG XL, distance 1 | 5.5 MB | copies to look at: a difference is hard to find |

[Why JPEG XL, the long version: every size, and the tests behind it](docs/why_jxl.md)

## Is it for you?

- **Yes**, if you export TIFFs from Capture One, Lightroom or another editor, scan film, or keep JPEGs, and want them to take less room.
- **Yes**, if you want light copies for the web and the phone as well.
- **Only JPEGs?** They get some 12 to 20 % smaller, not more, and the same JPEG can come back at any time. Fewer programs open the new files: good for an archive, not for photos you send to others.
- **Nothing runs by itself.** *Sync* looks and converts when you press its button. For scheduled runs there are [the scripts](docs/python.md).
- **No**, if you look for a RAW converter or a viewer. It takes no RAW files: it starts from what your editor exports.

## Download and first start

You need Windows 11, 64-bit. Windows 10 has not been tried yet. Nothing else has to be installed.

1. Download **`jxl-photo-3.0.0-beta1-windows-x64.zip`** from the [release page](https://github.com/rsilvabr/jxl-photo/releases/tag/v3.0.0-beta1).
2. Right-click the zip and choose **Extract All**. Pick a place of your own, such as `D:\Programs`. The program does not start from inside the zip.
3. Open the new folder `jxl-photo` there and double-click **`jxl-photo`**.
4. Drop a folder with a few copies of your photos on the window. Click a photo to see it in *Compare*, then go to *Convert*.

**If a blue page says "Windows protected your PC":** Windows shows it for downloaded programs it does not know. This one is not signed, because a certificate costs money every year. Click **More info**, then **Run anyway**. A window without that button comes from Smart App Control ([what it is](docs/window.md#windows-protected-your-pc)). If you would rather check the file first, the release page has its SHA-256, a fingerprint you can compare ([how](docs/window.md#check-your-download)).

To remove the program, delete its folder ([what else it leaves](docs/window.md#remove-the-program)).

## What happens to your originals

**Converting, comparing and syncing never change, move or delete an original.** Only a program that you add yourself, photo-origin-tag, can write into them, after a yes each time ([more](docs/window_sync.md#the-origin-of-each-photo)). The menu and the scripts can delete or replace originals, but only when you ask for it. Everything runs on your computer; your photos are not sent anywhere.

- **Convert** writes new files into a new folder beside yours, such as `Travel - JXL masters`, or where you tell it to. A name that is already there is skipped, not replaced.
- **Sync**, only if you set it up to run, replaces older JPEG XL files with newer ones made from the same originals.
- **Free up space**, only when you press its button, compares each original with its JPEG XL file and moves it into a folder on the same drive. You can put all of them back. Deleting them for good is a second step, a week later, and you type how many. [How it works](docs/window_free_space.md)
- A TIFF kept as JPEG XL takes its colour profile, camera data, keywords and rating along. If a photo has something the new file cannot hold, such as Photoshop layers, the window lists that photo when the run ends.

Keep your originals until you have opened some results in the programs you use, and keep a backup. Above distance 0.1, keep the originals for good: such files are good copies, not masters. [Before you trust it with an archive](docs/window.md#before-you-trust-it-with-an-archive)

## Where the files open

JPEG XL is still new, so try one file in your own programs first.

| Program | JPEG XL files |
|---|---|
| **IrfanView** | Yes, with its JPEG XL plugin. It also shows the camera data |
| **XnView MP** | Yes |
| **Windows Explorer** | Thumbnails (the small pictures in a folder) need a helper. One comes in the zip, [jxl-thumb](https://github.com/rsilvabr/jxl-thumb): turn it on in *Settings*, *Programs* |
| **Lightroom Classic** | Adobe lists JPEG XL among its formats. Not tried here |
| **Capture One** | Do not count on it. Use *Get the TIFF back* |
| **Phones** | iPhones read it since iOS 17. On Android it depends on the app |

For anything else, *Convert* also makes ordinary JPEGs, and *Get the TIFF back* makes a 16-bit TIFF for your editor. If a photo looks wrong in a viewer: [common problems](docs/troubleshooting.md#viewers).

## Use it with Python

The window works with the same scripts jxl-photo has always had. They do more than the window, such as scheduled runs.

- **The menu, without Python:** `jxl-photo-cui` in the same folder asks step by step in a text window. *Open the JXL Photo menu* in *Settings*, *Sync* starts it too.
- **With Python 3.9 or newer:** download `jxl-photo-3.0.0-beta1-python.zip`. It has the same menu, and the scripts.

```powershell
pip install tifffile numpy pillow rich imagecodecs
py jxl_photo.py setup      # finds or downloads the other programs it needs; without "setup" it is the menu
```

[The scripts, from the start](docs/python.md) · [Install](docs/install.md) · [Every setting](docs/settings.md)

## What's new

v3.0.0-beta1 is the first version with a window, and the first where the program and the scripts come from one place. The conversions are those of v2.31.3, and everything the program did before still works in its menu, `jxl-photo-cui`. [All changes](docs/whats_new.md) · [Upgrading](docs/upgrading.md)

## Documentation

New here? Start with **[the window](docs/window.md)**.

| Page | What it is about |
|---|---|
| **The window** | |
| [The window](docs/window.md) | Checking the download, Photos, History, Settings, what to know before an archive, known limits, updating, removing |
| [Compare](docs/window_compare.md) | What each quality does to your photo, and where it shows |
| [Convert](docs/window_convert.md) | What photos can become, the way back, where the files go, how much of the computer to use |
| [Sync](docs/window_sync.md) | Keeping folders up to date, in which order, and presets |
| [Lists](docs/window_lists.md) | Several folders in one job, each in its own way |
| [Free up space](docs/window_free_space.md) | Taking originals out of the library, putting them back, and deleting them for good |
| [Where the new files go](docs/modes.md) | A new folder beside, and the modes 0 to 8, in one picture |
| [Common problems](docs/troubleshooting.md) | Windows' blue page, viewers, colours, refused or kept files |
| **About JPEG XL and your files** | |
| [Why JPEG XL](docs/why_jxl.md) | Sizes, and the tests behind the settings |
| [Film scans](docs/film_scans.md) | Why they are kept lossless, shown on a negative |
| [File sizes](docs/file_sizes.md) | Per camera and for scans, at every distance |
| [What is written into your files](docs/metadata_written.md) | Every field, and what it reveals |
| [Related programs](docs/related_projects.md) | Thumbnails in Explorer, the backup script, the program for those who stay with TIFF |
| How it works: [speed](docs/performance.md) · [design](docs/design_notes.md) · [colour](docs/jxl_color_internals.md) | For the curious: why it is fast, why it is made this way, how a JXL stores colour |
| **Releases** | |
| [What's new](docs/whats_new.md) | Each release in a few lines |
| [Known issues](docs/known_issues.md) | Faults that changed files: which versions, how to find them, what to do |
| [Version history](docs/version_history.md) | Every release in detail |

**Commands, Python and scheduled runs** have [their own documentation](docs/python.md#documentation). The window needs none of it.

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

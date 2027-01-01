# Your photos do not depend on JXL Photo

← [JXL Photo](../README.md) · [All pages](README.md)

JPEG XL is an open standard, and nothing locks your files to this program. This page needs only free programs that others make: `djxl`, from [libjxl](https://github.com/libjxl/libjxl), and [ExifTool](https://exiftool.org).

## What needs nothing special

- **The picture.** Programs that know JPEG XL open it. `djxl photo.jxl photo.png` makes a PNG, with 16 bits if the photo had 16.
- **Camera data, keywords, rating and captions.** They are ordinary EXIF and XMP, where photo programs look for them.
- **A packed JPEG.** `djxl photo.jxl photo.jpg` gives the JPEG back, byte for byte, as long as no other program has edited the file. `checksums.md5` beside the files proves it.

## When a note matters

A TIFF can hold a few things that JPEG XL has no place for. JXL Photo writes them into the file as short notes that everybody can read. They matter in three cases:

- **You want a TIFF with the original colour profile.** `djxl` writes a profile of its own that describes the same colours. The original one, to the byte, is in a note.
- **The profile is a scanner's, or eciRGB v2,** and the master was made with loss (0.1, for example). Such a file usually says "sRGB", because lossy JPEG XL cannot describe these profiles, and other programs show its colours wrong. The numbers in it are right, and the note has the profile they belong to. Film scans that the program recognises are kept without loss, and this does not concern them.
- **A TIFF had several pages,** such as a scan with an infrared page. Each page is a JXL of its own: `scan.jxl`, `scan_page2.jxl`. The notes say which belong together.

## The notes

They are in the XMP field `dc:Relation`, one line each:

```
exiftool -XMP-dc:Relation photo.jxl
```

| Note | What it is, and how to read it | Without it |
|---|---|---|
| `jxlphoto-iccprofile:…` | The original colour profile, as Base64. Files made up to version 2.18 have it in `CreatorTool` instead, after `ICC:` | The colours, as told above |
| `jxlphoto-mpg:…`, `jxlphoto-page:2`, `jxlphoto-pages:3` | The pages of one TIFF have the same `mpg` (and the same `jxlphoto-srcsum`), in one folder. `page` counts from 0, `pages` says how many files there must be | The names still show the pages, but not that one is missing |
| `jxlphoto-depth:8` | 8 or 16 bits in the TIFF | Nothing you see |
| `jxlphoto-subfiletype:4`, `jxlphoto-thumb` | 4: a scanner's infrared page. 1 or `thumb`: a small copy | A scanner program does not find its infrared |
| `jxlphoto-extrasamples:0` | A fourth channel: 0 is infrared or unknown, 1 or 2 transparency | Infrared is taken for transparency |
| `jxlphoto-icc:inherited` | The page had no profile of its own | The page gets the first page's |
| `jxlphoto-tifftag:…` | A tag of a scanner program, or the IPTC block: number, type, bytes in hex, byte order | That program's own data |
| `jxlphoto-codesum:…` | The start of the SHA-256 of the picture data. If it fits, not one bit has changed | Damage can stay unseen |

The others say how a file was made, or matter to JXL Photo only. The whole list: [what is written into your files](metadata_written.md).

## A small program that does it

[tools/get_tiffs_back.py](../tools/get_tiffs_back.py) reads these notes and makes the TIFFs. It uses nothing of JXL Photo, and is short enough to be read, or written again in another language.

```
pip install numpy tifffile
python get_tiffs_back.py "D:\Travel - JXL masters" "D:\Travel - TIFFs"
```

A few files also need ImageMagick; it says which. The Windows package of JXL Photo has all three in `tools`. The JXL files are only read, and the new folder must be empty.

Its TIFFs have the same pixels, profile, pages, keywords and captions as those of *Get the TIFF back*; JXL Photo's own tests compare the two. It says when a page is missing or a file is damaged.

It leaves out the exposure data of later pages, mostly a repetition of the first page's: they stay in the JXL files. The small preview that Capture One puts into its TIFFs is not made again.

← [JXL Photo](../README.md) · [All pages](README.md)

# Sizes and quality

← [JXL Photo](../README.md) · [All pages](README.md)

The **distance** is how far a file may be from the original: 0 is identical, a higher number is smaller.

## How large?

Megabytes, the middle of 10 to 20 photos for each size:

| | 45 megapixels | 24 megapixels | 12 megapixels |
|---|---|---|---|
| TIFF, 16-bit | 273 | 146 | 72 |
| JPEG XL, 0 (without loss) | 173 | 89 | 43 |
| 0.05 | 42 | 21 | 9.9 |
| 0.1 | 31 | 15 | 7.2 |
| 0.5 | 11 | 4.9 | 2.4 |
| 1 | 5.5 | 2.7 | 1.2 |

Fine detail and noise move the size more than the camera does.

An 8-bit TIFF gains less: it is kept without loss up to 0.1 ([why](guide_archive_tiffs.md#film-scans-and-8-bit-tiffs)).

**Film scans** are kept without loss by default ([why](film_scans.md)). On most scans tested, some 40 to 70 % of the TIFF is left:

| Scan | TIFF | JPEG XL, without loss |
|---|---|---|
| Negative with infrared, 16-bit, 91 megapixels | 739 | 447 |
| Slide with infrared, 16-bit, 31 megapixels | 254 | 181 |
| Negative, 8-bit, 84 megapixels | 257 | 137 |

A TIFF with ZIP compression, for comparison: 227 MB instead of 273 at 45 megapixels ([more](file_sizes.md#compared-with-a-zip-compressed-tiff)).

## How good?

What goes first is the fine grain in the dark. So this is the hardest test: a photo with flash, its unlit background pulled up as far as it goes.

![The photo of the test, and two places of it after the edit at the distances 0.05, 0.1, 0.5 and 1. In the unlit background the grain gets coarser at 0.5, and at 1 whole blocks have lost it](images/hard_edit.webp)

- **0.1** looked like the file without loss at 100%; from 300% on its grain differed slightly.
- **0.05** closes even that gap, for about a third more space.
- **0.5** made the grain a little softer, and **1** showed plain damage.
- The lit cake looked clean even at 1.

How far you can brighten a photo until it differs from the TIFF brightened the same way, at 200%:

| Distance | |
|---|---|
| 0 | it is the original |
| 0.05 | 5 stops |
| 0.1 | 4 stops |
| 0.2 to 0.3 | 2 to 3 stops |
| 0.5 | 1 to 2 stops |
| 0.7 to 1 | as it is; at normal size it looks the same |
| above 1 | the difference can show even as it is |

Measured in dark places of ten photos: the first number holds for nearly all, the second for seven or more.

**[See it in pictures](distances.md)**, at every distance.

## Why not a JPEG?

The moon by day, its noise removed, saved in colour. Later, from each file: turned into black and white, the sky brightened, more contrast. A cut of 1.3 megapixels, and the sizes are its own; all files in sRGB. JPEG 95 shows blocks and bands, JPEG 100 a fine speckle. The JXLs show neither.

![The moon in colour as it was saved, then in a grey sky from the TIFF (5.8 MB), JXL 0.1 (176 KB), JPEG 100 (524 KB), JXL 0.3 (46 KB) and JPEG 95 (83 KB). Blocks and bands at JPEG 95, a smooth sky from both JXLs](images/moon_jpeg_or_jxl.webp)

**The files are this small because the sky is smooth and the noise is gone.** Most photos shrink to about a ninth at 0.1.

[More comparisons, close up](distances.md#every-distance-photo-by-photo)

## Which one?

- **Masters, the files you keep: 0.1.** It is the recommendation, and the program starts there.
- **With extra caution: 0.05.** The author uses it.
- **Copies to look at: 0.5 to 1.** 0.7 still keeps the grain at 200%, 1 begins to smooth it.

The answer in two minutes, with what to export: [two choices](two_choices.md). More for [masters](guide_archive_tiffs.md#which-distance) and for [copies](guide_copies.md).

## More

- [All the measurements](file_sizes.md): every distance, camera and scan, and what a higher effort buys.
- [The author's posts on r/jpegxl](file_sizes.md#posts-on-rjpegxl), and what they found.

← [JXL Photo](../README.md) · [All pages](README.md)

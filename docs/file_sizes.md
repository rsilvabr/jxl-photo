# All the measurements

← [JXL Photo](../README.md) · [All pages](README.md)

For the curious. If you only want an idea of how large the files get and which
distance to take, read [Sizes and quality](why_jxl.md) instead.

**On this page:** [Grain](#grain-after-heavy-editing-and-as-it-is) · [Every distance](#every-distance-from-a-16-bit-and-an-8-bit-tiff) · [Film scans](#film-scans) · [Camera photos](#camera-photos) · [ZIP-compressed TIFFs](#compared-with-a-zip-compressed-tiff) · [Effort 7 or 9?](#effort-7-or-9) · [Posts on r/jpegxl](#posts-on-rjpegxl) · [How it was measured](#how-it-was-measured)

## Grain: after heavy editing and as it is

Two different questions, so two different tests: how a lossy master holds up
when it is edited hard later, and how much grain a copy keeps when it is only
looked at.

### After heavy editing (stress test)

Everything in this test is about one area of one photo, AFTER a heavy edit.
The photo is a 16-bit TIFF of a flash shot, encoded at `d=0.05`, `0.1`, `0.5`
and `1.0` (effort 7) and decoded back to TIFF. The area compared is its unlit
background: no light reached it, so it holds nothing but grain (little noise
reduction was applied). Each TIFF was then edited the same way in Capture
One — shadows +100, blacks +100, exposure unchanged — to pull that black up
as far as it goes. The exposure was left alone so that the lit part could be
compared in the same picture. The dark area is the worst place on purpose: the encoder treats
near-black as unimportant and compresses it more.

Looked at again later with the exposure at +2 stops: the same result.

![The photo of the test, and two places of it after the edit at the distances 0.05, 0.1, 0.5 and 1. In the unlit background 0.05 and 0.1 show the same fine grain, 0.5 a coarser one, and at 1 whole blocks have lost it. A golden letter on the lit cake looks the same in all four](images/hard_edit.webp)

That lifted black, against the lossless file:

| Zoom, after the edit | `d=0.05`, `d=0.1` | `d=0.5` | `d=1.0` |
|---|---|---|---|
| 100% | same as lossless | grain slightly soft | visible artifacts |
| 300–800% | `d=0.1`: the grain looks a little different, seen only by flipping between the files | artifacts, like `d=1.0` at 100% | — |

The lit subject held up far better: it looked clean even at `d=1.0`. That is
why `d=0.1` is the recommendation for masters; `d=0.05` closes the last small
gap for about a third more space (42 against 31 MB at 45 MP, still a quarter of
lossless), and jxl-photo's author uses it, out of caution. More numbers
(distance, error and SNR, 16-bit against 8-bit):
[the r/jpegxl post](https://www.reddit.com/r/jpegxl/comments/1sp9qbj/analysis_jxl_distance_and_snr_16bit_vs_8bit_jpeg/).

### Without editing (the photo as it is)

No edit here: the photos are looked at as they are. Zoomed in to 200%,
`d=1.0` smooths the grain a little; `d=0.7` keeps it. Measured on three grainy
photos (ISO 25600 among them), as sRGB copies against a lossless decode: the
luminance grain is 94–98% intact at `d=1.0` and 98% or more from `d=0.6`
down. The **colour** grain is what the encoder simplifies first: it stays
close to the original at `d=0.1` and below, and already differs more at
`d=0.2`, the next distance measured (nothing between the two was tested, so
the change may start anywhere in that range). So `d=0.7` is a light file
that keeps the grain's texture, not its exact colour noise. The menu offers
it as "visually lossless (keeps the grain texture)".

### The colour space: a white balance corrected later

About sRGB and ProPhoto, not about JPEG and JPEG XL ([the
picture](two_choices.md#1-what-to-export)). Two whole photos, stored
as if 3000 K light had been kept for daylight, saved, corrected, and compared
with the ProPhoto TIFF treated the same way: the mean colour of areas of 64 × 64
pixels, the share that is off by more than 3 (dE), and the worst one. Measured on
2026-12-28; the JPEGs of quality 95 here are 4:2:0.

| | landscape | red cake |
|---|---|---|
| **Saved in ProPhoto:** `d=0.1` | 0% / 0.5 | 0% / 2.8 |
| `d=0.5` | 0% / 1.7 | 0% / 5.6 |
| JPEG 95 | 3% / 5 | 0% / 2 |
| **Saved in sRGB:** TIFF, not compressed | 12% / 22 | not measured |
| `d=0.1` | 15% / 22 | not measured |
| JPEG 100 | 13% / 22 | 15% / 24 |
| JPEG 95 | 23% / 22 | 16% / 25 |

The photo of the picture, a snowy mountain behind yellow flowers, shows it more: the
TIFF saved in sRGB, not compressed, has 31% of its areas off, the worst by 43. A
small change shows little on an sRGB screen: made 800 K warmer or cooler later, 0% and
2% of the areas are off; saved 800 K too warm and corrected, 20%, the worst by 5.

The blue of the two photos in the table was cut to zero in 25% and 13% of the pixels
when they were saved in sRGB, whatever the format; a TIFF saved in sRGB has lost the
same. The landscape made too magenta instead, as by a bad scan, drifted less: 3%
of the areas in sRGB from either format, none at `d=0.1` in ProPhoto.

### A smooth sky, edited

**Black and white, the blue darkened, with contrast** ([the
picture](distances.md#every-distance-photo-by-photo)). JPEG XL and JPEG from the same 16-bit sRGB
picture, so that only the compression differs. SSIMULACRA 2 of 1000 × 1000 pixels:

| | `d=0.05` | `d=0.1` | `d=0.3` | `d=0.5` | `d=0.7` | `d=1` | JPEG 100 | JPEG 95 | JPEG 90 |
|---|---|---|---|---|---|---|---|---|---|
| The picture | 92 | 90 | 84 | 79 | 72 | 68 | 68 | 44 | 38 |
| Another sky, with cloud and more contrast | 86 | 79 | 62 | 51 | 39 | 26 | 63 | 36 | 22 |

**In colour,** contrast × 3 around its own mean, three photos. Here the colour space
counts too: 8 bits have wider steps in ProPhoto, 16 bits have enough in both.

| | 1 | 2 | 3 |
|---|---|---|---|
| `d=0.1`, ProPhoto | 93 | 91 | 93 |
| `d=0.3`, ProPhoto | 85 | 81 | 84 |
| `d=0.5`, ProPhoto | 77 | 70 | 76 |
| JPEG 100, sRGB | 82 | 83 | 82 |
| JPEG 95, sRGB | 69 | 69 | 68 |
| JPEG 100, ProPhoto | 81 | 63 | 78 |
| JPEG 95, ProPhoto | 68 | 40 | 61 |

### How far it can be brightened (stops)

The table behind [what each distance does, in pictures](distances.md). Ten
16-bit photos (Z7, Z8, D810, D700, Zf; three of them dark ones); of each the
darkest part that still has detail, 1500 × 1000 pixels in sRGB. Compressed, then
both sides made brighter from 16 bits, and compared with the TIFF by SSIMULACRA 2. It counts as
"still looks like the original" while the **worst** of the ten has 80 or more.
The author's own eye, in a shuffled test at 200%, drew nearly the same line. A
score is no eye, and a bright photo stands more. Measured on 2026-12-28.

**Measured again on 2026-12-29.** In so large a place bright parts blow out when it is
brightened. They are white on both sides, so they lift the score. So the numbers on the
pages are now from 300 × 240 pixels with as little blown out as can be, near the same place.
How many photos have 80 or more there (some have no such place at +5 and +6):

| | +2 stops | +3 | +4 | +5 | +6 |
|---|---|---|---|---|---|
| `d=0.05` | 10 of 10 | 10 of 10 | 10 of 10 | 8 of 9 | 4 of 7 |
| `d=0.1` | 10 of 10 | 10 of 10 | 9 of 10 | 4 of 9 | 2 of 7 |
| `d=0.2` | 10 of 10 | 8 of 10 | 6 of 10 | 4 of 8 | 1 of 6 |
| `d=0.3` | 10 of 10 | 7 of 10 | 6 of 10 | 4 of 8 | 1 of 6 |
| `d=0.5` | 7 of 10 | 5 of 10 | 3 of 10 | 0 of 8 | 0 of 6 |
| JPEG 100 | 10 of 10 | 7 of 10 | 6 of 10 | 3 of 9 | 1 of 7 |

The two that just miss: 79.9 for `d=0.05` at +5, 79 for `d=0.1` at +4.

<details>
<summary>The first scores, on the large place: median / worst photo</summary>

| | as it is | +1 stop | +2 | +3 | +4 |
|---|---|---|---|---|---|
| `d=0.05` | 96.8 / 95.0 | 96.3 / 93.5 | 95.4 / 93.4 | 94.1 / 92.7 | 92.5 / 90.4 |
| `d=0.1` | 96.0 / 94.5 | 95.0 / 93.0 | 93.1 / 91.8 | 91.5 / 87.2 | 89.8 / 81.4 |
| `d=0.2` | 94.5 / 92.9 | 92.7 / 91.0 | 90.8 / 85.1 | 88.5 / 76.6 | 86.0 / 66.2 |
| `d=0.3` | 93.2 / 91.0 | 91.2 / 88.0 | 88.3 / 80.1 | 85.9 / 68.9 | 82.3 / 55.2 |
| `d=0.5` | 91.0 / 88.2 | 87.8 / 83.1 | 83.6 / 71.8 | 80.9 / 55.7 | 76.9 / 36.0 |
| `d=0.7` | 88.5 / 84.4 | 83.1 / 77.2 | 78.2 / 61.3 | 74.9 / 38.7 | 69.7 / 12.2 |
| `d=1` | 85.7 / 80.3 | 79.3 / 72.1 | 72.6 / 53.2 | 68.5 / 27.2 | 63.0 / -2.1 |
| `d=2` | 78.0 / 69.3 | 71.8 / 62.3 | 58.5 / 39.2 | 52.2 / 9.4 | 43.5 / -21.6 |
| JPEG 100 | 94.2 / 92.1 | 92.1 / 88.5 | 89.7 / 80.3 | 86.7 / 67.7 | 82.0 / 51.4 |
| JPEG 95 | 90.6 / 88.7 | 86.9 / 81.4 | 83.7 / 68.1 | 79.5 / 48.3 | 74.0 / 24.4 |

Farther: `d=0.05` has 90.1 / 87.3 at +5, 87.5 / 84.1 at +6 and 83.5 / 76.6 at
+7; `d=0.1` has 86.6 / 75.1 at +5. The JPEGs are 4:4:4. In the grainy dark parts
of these photos the best JPEG stands about as much as `d=0.3`: the grain hides
the steps of its 8 bits. On a smooth dark sky, made on the computer and
brightened by 4 stops, it showed bands (score 48) where `d=0.3` showed none (94).

</details>

## Every distance, from a 16-bit and an 8-bit TIFF

The menu shows these numbers when you choose a distance. The photos are those
of [the camera tables](#camera-photos) plus 10 from a Nikon D700 (12 MP). 45 MP is the Z7 and
the Z8 together (20 photos), 24 MP the Zf, 12 MP the D700. The 8-bit TIFFs are
the same exports rounded to 8 bits, with the same ICC profile. ZIP is
ImageMagick's `-compress zip`, the one tiff-workflow writes; it is smaller than
Capture One's own zip. Measured on 2026-11-06 with `jxl_tiff_encoder.py`
v2.23.0, effort 7, without the Explorer thumbnail. Each cell is the median in MB.

| | 45 MP | 24 MP | 12 MP |
|---|---|---|---|
| TIFF 16-bit, uncompressed | 273 | 146 | 72 |
| TIFF 16-bit, ZIP | 227 | 120 | 60 |
| TIFF 8-bit, uncompressed | 136 | 73 | 36 |
| TIFF 8-bit, ZIP | 61 | 30 | 16 |
| Lossless, from 16-bit | 173 | 89 | 43 |
| Lossless, from 8-bit | 43 | 21 | 10 |
| `d=0.05`, from 16-bit | 42 | 21 | 9.9 |
| `d=0.05`, from 8-bit | 47 | 23 | 11 |
| `d=0.1` | 31 | 15 | 7.2 |
| `d=0.2` | 21 | 10 | 4.8 |
| `d=0.3` | 16 | 7.6 | 3.5 |
| `d=0.5` | 11 | 4.9 | 2.4 |
| `d=0.7` | 7.8 | 3.7 | 1.7 |
| `d=1` | 5.5 | 2.7 | 1.2 |
| `d=2` | 2.8 | 1.4 | 0.57 |
| `d=3` | 1.8 | 0.94 | 0.37 |
| `d=5` | 1.1 | 0.64 | 0.26 |
| `d=10` | 0.56 | 0.41 | 0.15 |
| `d=25` | 0.29 | 0.16 | 0.08 |

- **From `d=0.2` on, the bit depth of the TIFF does not matter.** The encoder works
  in its own colour space, and an 8-bit TIFF gives the same file within 2%. At
  `d=0.1` the 8-bit one is 6% larger.
- **An 8-bit TIFF is small lossless:** a quarter of the 16-bit lossless file. At
  `d=0.05` it comes out *larger* than its own lossless file, and at `d=0.1` it
  is about a quarter smaller. That is why the encoder archives 8-bit TIFFs
  lossless up to `d=0.1` (`EIGHT_BIT_DISTANCE`, see the
  [encoder README](README_jxl_tiff_encoder.md#8-bit-tiffs-are-archived-lossless-at-low-distances-eight_bit_distance)).
- **From `d=10`, libjxl halves the resolution by itself** and scales the image
  back up when it is decoded. The file barely shrinks after that, and fine
  detail goes soft (a sweep of 8 photos, d=1 to 25, on 2026-11-06). For a
  smaller copy, resizing it (`--resize-long`) works better than a higher
  distance.

<details>
<summary>The same table with the spread: the middle 80% of the photos in brackets</summary>

| | 45 MP | 24 MP | 12 MP |
|---|---|---|---|
| TIFF 16-bit, uncompressed | 273 | 146 | 72 |
| TIFF 16-bit, ZIP | 227 (216–241) | 120 (115–132) | 60 (56–61) |
| TIFF 8-bit, uncompressed | 136 | 73 | 36 |
| TIFF 8-bit, ZIP | 61 (50–78) | 30 (24–45) | 16 (12–22) |
| Lossless, from 16-bit | 173 (152–187) | 89 (82–101) | 43 (40–46) |
| Lossless, from 8-bit | 43 (33–54) | 21 (18–29) | 10 (7.7–12) |
| `d=0.05`, from 16-bit | 42 (36–51) | 21 (19–26) | 9.9 (7.9–12) |
| `d=0.05`, from 8-bit | 47 (39–54) | 23 (22–27) | 11 (8.8–13) |
| `d=0.1` | 31 (24–38) | 15 (13–20) | 7.2 (5.4–9.2) |
| `d=0.2` | 21 (15–27) | 10 (8.2–15) | 4.8 (3.7–6.9) |
| `d=0.3` | 16 (11–22) | 7.6 (5.8–12) | 3.5 (2.5–5.7) |
| `d=0.5` | 11 (7.0–16) | 4.9 (3.5–9.3) | 2.4 (1.4–4.3) |
| `d=0.7` | 7.8 (4.4–13) | 3.7 (2.2–8.1) | 1.7 (0.9–3.5) |
| `d=1` | 5.5 (3.0–10) | 2.7 (1.4–6.2) | 1.2 (0.6–2.8) |
| `d=2` | 2.8 (1.6–6.2) | 1.4 (0.6–3.0) | 0.57 (0.33–1.6) |
| `d=3` | 1.8 (1.0–4.4) | 0.94 (0.43–1.8) | 0.37 (0.23–1.1) |
| `d=5` | 1.1 (0.6–2.8) | 0.64 (0.33–1.0) | 0.26 (0.15–0.80) |
| `d=10` | 0.56 (0.23–1.8) | 0.41 (0.17–0.73) | 0.15 (0.08–0.60) |
| `d=25` | 0.29 (0.11–0.88) | 0.16 (0.10–0.32) | 0.08 (0.05–0.24) |

</details>

## Film scans

Scans are archived lossless by default (`SCAN_DISTANCE = 0`): a scan can only
be redone by scanning the film again ([why, shown on a negative](film_scans.md)). The lossless file kept 40–70% of the
uncompressed TIFF's size on most of these scans (29% on the smallest VueScan file).
Sizes in MB:

| Scan | Software | Size | TIFF | Lossless | `d=0.05` | `d=0.1` | `d=0.5` | `d=1.0` |
|---|---|---|---|---|---|---|---|---|
| Colour negative + IR, 16-bit | SilverFast | 91 MP | 739 | 447 | 106 | 71.8 | 16.4 | 6.9 |
| Slide + IR, 16-bit | SilverFast | 31 MP | 254 | 181 | 52.7 | 39.0 | 15.7 | 8.3 |
| Colour negative + IR, 16-bit, linear | VueScan | 32 MP | 257 | 167 | 67.6 | 56.7 | 40.9 | 38.2 |
| Colour + IR, 16-bit | VueScan | 9 MP | 68.6 | 19.9 | 15.9 | 14.8 | 11.7 | 10.7 |
| Colour negative, 16-bit | Epson Scan | 16 MP | 70.4 | 53.7 | 11.7 | 8.1 | 2.7 | 1.2 |
| Colour, 16-bit | Epson Scan | 11 MP | 66.0 | 47.4 | 13.4 | 9.5 | 3.3 | 1.5 |
| B&W, 16-bit gray | Epson Scan | 9 MP | 18.6 | 12.1 | 6.1 | 5.0 | 2.5 | 1.6 |
| Colour negative, 8-bit | SilverFast | 84 MP | 257 | 137 | 114 | 86.0 | 36.9 | 22.0 |
| Colour negative, 8-bit | SilverFast | 8 MP | 23.1 | 15.2 | 13.5 | 10.2 | 4.2 | 2.5 |
| Colour, 8-bit (lab scan) | Noritsu | 14 MP | 24.9 | 17.6 | 15.5 | 11.4 | 4.4 | 2.5 |
| Colour, 8-bit | Epson Scan | 6 MP | 18.9 | 11.6 | 9.8 | 7.7 | 3.7 | 2.2 |
| B&W, 8-bit gray | SilverFast | 34 MP | 34.3 | 18.5 | 23.9 | 19.5 | 10.1 | 6.7 |
| B&W, 8-bit gray | SilverFast | 39 MP | 20.8 | 14.7 | 22.7 | 18.1 | 8.4 | 4.9 |

- **8-bit scans: keep them lossless.** `d=0.05` and `d=0.1` save little over
  lossless on 8-bit colour, and on 8-bit gray they are *larger* than lossless.
  This matches the [16-bit vs 8-bit analysis](https://www.reddit.com/r/jpegxl/comments/1sp9qbj/analysis_jxl_distance_and_snr_16bit_vs_8bit_jpeg/):
  for lossy JXL an 8-bit source does not give a smaller file.
- The SilverFast files store the IR channel as a page of its own (plus a small
  preview page), and every page shrinks with the distance. The VueScan files
  keep IR as a fourth channel of the same image; those barely shrink at
  `d=0.5`–`1.0`.
- The TIFF column is the file as the scanner saved it; some were already
  zip-compressed. The SilverFast negative's 739 MB includes its IR page.

## Camera photos

| Camera | Uncompressed TIFF | Lossless | `d=0.05` | `d=0.1` | `d=0.5` | `d=1.0` |
|---|---|---|---|---|---|---|
| Nikon Z7 | 273 MB | 174 MB (138–192) | 44 MB (38–56) | 32 MB (27–42) | 12 MB (7–18) | 6.3 MB (3.0–11.7) |
| Nikon Z8 | 273 MB | 170 MB (161–176) | 42 MB (36–46) | 30 MB (24–34) | 11 MB (7–13) | 5.5 MB (3.7–8.2) |
| Nikon Zf | 146 MB | 89 MB (82–101) | 21 MB (19–26) | 15 MB (13–20) | 4.9 MB (3.5–9.3) | 2.7 MB (1.4–6.1) |

Capture One's zip compression saves little on 16-bit files: about 255 MB for a
full Z7/Z8 frame, 139 MB for the Zf. The Z7 and the Z8 give nearly the same
sizes, so on a given sensor the photo matters more than the camera: fine
detail and noise (high ISO) make a file larger, smooth skies and soft
backgrounds make it smaller. The spread grows with the distance: at `d=1.0`
the largest photo of a camera is up to six times the smallest.

Per photo (MB; "Size" is what is left after cropping):

<details>
<summary>Nikon Z7, photo by photo</summary>

| Photo | ISO | Size | TIFF (zip) | Lossless | `d=0.05` | `d=0.1` | `d=0.5` | `d=1.0` |
|---|---|---|---|---|---|---|---|---|
| Z7 #1 | 64 | 45 MP | 266 | 192 | 55.7 | 41.7 | 18.5 | 12.0 |
| Z7 #2 | 64 | 40 MP | 230 | 178 | 50.7 | 37.4 | 16.1 | 10.2 |
| Z7 #3 | 200 | 44 MP | 254 | 182 | 49.8 | 36.9 | 15.4 | 10.1 |
| Z7 #4 | 200 | 43 MP | 243 | 169 | 44.7 | 33.0 | 13.3 | 8.4 |
| Z7 #5 | 80 | 45 MP | 248 | 163 | 38.6 | 28.4 | 10.4 | 4.7 |
| Z7 #6 | 220 | 45 MP | 253 | 173 | 42.5 | 32.3 | 14.0 | 8.0 |
| Z7 #7 | 64 | 45 MP | 146 | 129 | 38.3 | 27.4 | 5.5 | 2.0 |
| Z7 #8 | 64 | 45 MP | 194 | 175 | 41.9 | 30.9 | 7.0 | 3.0 |
| Z7 #9 | 280 | 43 MP | 241 | 131 | 27.6 | 20.0 | 7.9 | 4.2 |
| Z7 #10 | 320 | 45 MP | 262 | 172 | 46.3 | 32.4 | 9.5 | 4.1 |

</details>

<details>
<summary>Nikon Z8, photo by photo</summary>

| Photo | ISO | Size | TIFF (zip) | Lossless | `d=0.05` | `d=0.1` | `d=0.5` | `d=1.0` |
|---|---|---|---|---|---|---|---|---|
| Z8 #1 | 72 | 44 MP | 251 | 169 | 44.6 | 32.6 | 12.8 | 7.9 |
| Z8 #2 | 90 | 45 MP | 258 | 173 | 42.7 | 30.9 | 11.2 | 5.9 |
| Z8 #3 | 400 | 38 MP | 225 | 152 | 40.2 | 29.9 | 12.7 | 7.6 |
| Z8 #4 | 64 | 45 MP | 253 | 164 | 38.5 | 27.2 | 9.5 | 5.5 |
| Z8 #5 | 64 | 45 MP | 245 | 151 | 30.4 | 19.9 | 5.8 | 2.7 |
| Z8 #6 | 64 | 45 MP | 252 | 160 | 35.7 | 23.8 | 7.3 | 3.6 |
| Z8 #7 | 64 | 45 MP | 264 | 168 | 40.9 | 28.7 | 9.6 | 4.7 |
| Z8 #8 | 100 | 45 MP | 256 | 173 | 45.5 | 32.7 | 12.5 | 7.0 |
| Z8 #9 | 72 | 45 MP | 255 | 164 | 41.5 | 29.7 | 10.5 | 5.3 |
| Z8 #10 | 720 | 30 MP | 178 | 116 | 28.1 | 20.8 | 7.3 | 3.3 |

</details>

<details>
<summary>Nikon Zf, photo by photo</summary>

| Photo | ISO | Size | TIFF (zip) | Lossless | `d=0.05` | `d=0.1` | `d=0.5` | `d=1.0` |
|---|---|---|---|---|---|---|---|---|
| Zf #1 | 100 | 24 MP | 141 | 86.7 | 18.8 | 12.9 | 3.5 | 1.6 |
| Zf #2 | 100 | 8 MP | 49.5 | 30.0 | 6.9 | 4.8 | 1.5 | 0.8 |
| Zf #3 | 1100 | 24 MP | 137 | 91.3 | 21.4 | 15.8 | 5.6 | 3.2 |
| Zf #4 | 250 | 23 MP | 133 | 89.8 | 22.2 | 16.3 | 6.3 | 3.8 |
| Zf #5 | 140 | 24 MP | 136 | 82.2 | 18.3 | 12.3 | 2.7 | 1.1 |
| Zf #6 | 220 | 24 MP | 131 | 83.2 | 18.9 | 13.5 | 4.0 | 2.0 |
| Zf #7 | 100 | 23 MP | 132 | 87.0 | 21.9 | 15.7 | 6.0 | 3.6 |
| Zf #8 | 400 | 24 MP | 131 | 79.3 | 19.5 | 13.2 | 3.7 | 1.4 |
| Zf #9 | 200 | 24 MP | 143 | 102 | 30.0 | 22.5 | 10.0 | 6.4 |
| Zf #10 | 4000 | 24 MP | 142 | 101 | 26.2 | 20.1 | 9.3 | 6.1 |

</details>

## Compared with a ZIP-compressed TIFF

[tiff-workflow](https://github.com/rsilvabr/tiff-workflow) recompresses TIFFs
losslessly with ZIP/Deflate and needs no libjxl. A 45 MP photo (medians, MB):

| Format | 16-bit | 8-bit |
|--------|:------:|:-----:|
| Uncompressed TIFF | 273 | 136 |
| **ZIP/Deflate (tiff-workflow)** | 227 (~17% smaller) | 61 (~55% smaller) |
| JXL lossless (this toolkit) | 173 (~37% smaller) | 43 (~68% smaller) |
| **JXL `d=0.1` (this toolkit)** | 31 (~89% smaller) | 43 — kept lossless: lossy would save only ~10 MB |

## Effort 7 or 9?

Effort 7 is the default, and on files this size it is the better choice:

| Distance | Effort 9 vs 7, size | Quality | Time (10 photos, 45 MP) |
|---|---|---|---|
| Lossless | **+0.6% larger** (28 of 30 photos) | identical (lossless) | 134 s → 442 s |
| `d=0.05`, `0.1`, `0.5` | same (−0.1%) | identical: same ssimulacra2 and butteraugli on all 30 photos | ~30 s → ~30 s |
| `d=1.0` | −2% in total (−8% to +12% per photo) | slightly better per byte (see below) | 30 s → 502 s |

Why it comes out this way:

- **Large images are encoded in chunks.** cjxl 0.12 splits a large image into
  chunks to save memory and time, and effort 9's extra work does not pay
  off across those chunks. On two Zf photos, plain cjxl gave:

  | | Photo A | Photo B |
  |---|---|---|
  | `-e 7` | 82.18 MB, 10 s | 91.27 MB, 11 s |
  | `-e 8` | 82.46 MB, 32 s | 90.64 MB, 36 s |
  | `-e 9` | 82.96 MB, 69 s | 91.06 MB, 74 s |
  | `-e 7 --buffering=0` | 81.03 MB, 73 s | 90.19 MB, 82 s |
  | `-e 9 --buffering=0` | 80.90 MB, 316 s | 89.10 MB, 327 s |

  `--buffering 0` (the encoder accepts it) encodes the whole image at once.
  It is what makes a lossless file smaller (about 1.2–1.4% here, for 7× the
  time and much more memory); effort 9 adds little on top of it.
- **From `d=0.05` to `d=0.5`, effort 9 changes nothing measurable** on images
  this size: same size, same scores.
- **At `d=1.0`, effort 9 aims closer to the requested distance.** It shrinks
  the photos effort 7 made better than needed (up to −8%) and grows the ones it
  made worse (up to +12%). The largest error per photo (butteraugli max,
  median) drops from 1.66 to 1.35. Compared with effort 7 at the same file
  size (interpolated between its `d=0.5` and `d=1.0` results), effort 9 scores
  slightly better on 28 of the 30 photos: +0.15 ssimulacra2, about what 1.5%
  more file would buy. That is real, but it costs 16× the time on a 45 MP photo.
  On small images, such as resized copies, effort 9 is cheap and worth it.

| | ssimulacra2 (median) | butteraugli 3-norm | butteraugli max |
|---|---|---|---|
| `d=0.05`, e7 and e9 | 90.06 | 0.047 | 0.17 |
| `d=0.1`, e7 and e9 | 89.71 | 0.091 | 0.32 |
| `d=0.5`, e7 and e9 | 87.08 | 0.380 | 1.01 |
| `d=1.0`, e7 | 82.58 | 0.614 | 1.66 |
| `d=1.0`, e9 | 82.52 | 0.625 | 1.35 |

These numbers hold for libjxl 0.12.0 with its default buffering, and for
0.13.0: on nine 16-bit photos and scans (lossless e7, d=0.05/0.1/1 e7, d=0.5
e9) it wrote byte-identical files, with the same ssimulacra2 (measured
2026-11-14; e9 about a quarter faster). Other versions may behave differently.

## Posts on r/jpegxl

The numbers behind these settings are measured and posted on r/jpegxl, on 16-bit ProPhoto exports from Capture One:

- [Distance, error and SNR](https://www.reddit.com/r/jpegxl/comments/1s6k718/analysis_jxl_distance_error_and_snr_analysis/): per-pixel SNR from `d=0.01` to `d=10` on a 45 MP photo. `d=1.0` is the sweet spot for pixels above 30 dB, `d=0.3–0.5` for 40 dB, and `d=0.05` for 50 dB: over 90% of the pixels stay above 50 dB, and not one pixel falls below 20 dB. That is where the archival setting comes from; the stress test above is from the same post.
- [16-bit vs 8-bit, and JPEG](https://www.reddit.com/r/jpegxl/comments/1sp9qbj/analysis_jxl_distance_and_snr_16bit_vs_8bit_jpeg/): for lossy JXL an 8-bit file is **not** smaller than a 16-bit one, and it keeps less signal, so there is no reason to go 8-bit. JPEG needs 5–15× the file size to get close to JXL.
- [Generation loss](https://www.reddit.com/r/jpegxl/comments/1wlmfw0/my_jxl_archive_tool_refuses_bad_recompressions_i/): one recompression from an archived `d=0.1` down to `d=1.0` costs 0.02 dB, but reaching the same file size in many small steps costs up to 9 dB. That is why the recompressor goes to the target in one shot, counts generations, and refuses counterproductive re-encodes.

The per-pixel SNR analyzer used in the first two is [jxl-quality-analyzer](https://github.com/rsilvabr/jxl-quality-analyzer); the harness, raw results and figures of the third are in [jxl-generation-loss](https://github.com/rsilvabr/jxl-generation-loss).

## How it was measured

- **Camera photos:** 10 per camera from 5 shoots in 2024–2026 (flowers,
  landscapes, portraits, travel, an air show, animals), ISO 64–4000. All are 16-bit
  ProPhoto (gamma 2.2) TIFFs exported from Capture One, zip-compressed, some of
  them cropped.
- **Film scans:** 13 scans from SilverFast, VueScan, Epson Scan and a Noritsu lab
  scanner: colour and black and white, 8 and 16 bits, with and without an IR
  channel.
- **Encoder:** `jxl_tiff_encoder.py` v2.18.0 with cjxl 0.12.0, effort 7 (the
  default), without the Explorer thumbnail box, which adds a small 768 px JPEG.
  Scans used `--scan-distance same` so that the lossy columns apply to them too;
  by default they are archived lossless.
- **Uncompressed TIFF** = width × height × 6 bytes (16-bit RGB).
- **Summary ranges** are the middle 8 of the 10 photos (the smallest and the
  largest left out). Cropped photos are scaled to the full sensor by their size
  per pixel.
- **Quality** is measured against the original pixels with `ssimulacra2` and
  `butteraugli_main` (`--pnorm 3`) from libjxl 0.12.0: higher ssimulacra2 and
  lower butteraugli are better.

← [JXL Photo](../README.md) · [All pages](README.md)

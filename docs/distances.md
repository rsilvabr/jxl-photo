# What each distance does, in pictures

**English** · [Português](distances.pt-BR.md) · [日本語](distances.ja.md)

← [JXL Photo](../README.md) · [All pages](README.md)

Each JXL and JPEG is made straight from a 16-bit TIFF. In short: [two choices](two_choices.md).

How many stops you can brighten a photo and keep **very high quality**: 80 or more in [SSIMULACRA 2](https://github.com/cloudinary/ssimulacra2), against the TIFF brightened as much. Side by side at 100%, most people see no difference.

| Distance | |
|---|---|
| 0 | lossless |
| 0.05 | 5 stops |
| **0.1** | **4 stops: the recommendation** |
| 0.2 to 0.3 | 2 to 3 stops |
| 0.5 | 1 to 2 stops |
| 0.7 to 1 | as it is; at normal size it looks the same |
| above 1 | the difference can show even as it is |

Past that, the finest grain goes first; blocks come last.

The table is what nearly every photo held. **A photo that is easy to compress holds more:** the last one here, with little grain, takes 7 stops at 0.1.

[![Six photos, 2 to 7 stops brighter, each from the TIFF, from JXL 0.1 and from JPEG 100](images/distances_summary.webp)](images/distances_summary.webp)

Up to 3 stops the three look alike; the JXL is smallest. From 4 the JPEG gets specks in the dark, at 6 it loses detail.

Measured on ten 16-bit photos, in dark places that do not blow out. The lower number held for nearly all, the higher for seven or more. Negatives: [film scans](film_scans.md).

In a shuffled test, the author could not tell 0.1 from the TIFF at 3 stops; at 4, they found it twice in three.

## How much of the shadows do you want to keep?

**The score in each corner** says how close the cut-out is to the TIFF: from 80 on most people see no difference, at 60 a little is lost, at 40 you will see it. A few points are nothing, and equal scores can look different, because a JXL turns smooth where a JPEG turns noisy.

[![Five photos, 3 to 7 stops brighter: for a score of 80, 60 and 40 the JXL and the JPEG that come closest, with their sizes; from 4 stops on no JPEG reaches 80](images/distances_levels.webp)](images/distances_levels.webp)

For each photo, the JXL and the JPEG that come closest to a score of 80, 60 and 40, in the dark place of the orange frame. The distance for a score varies by photo and stops: these numbers are examples, not settings. They fail in different ways: a JXL turns smooth and loses grain and detail; a JPEG adds noise, blocks and false detail, so it may look sharper than it is.

At the same file size the JXL scored higher in every photo here, often by far. And JPEG has a low ceiling: even at 100 it holds 2 to 3 stops; the best lossy JXL holds 5.

## Every distance, photo by photo

The orange frame shows the cut-out, at 200%. Sizes: whole file, as Windows counts, TIFFs in ZIP. Above: millions of bytes, TIFFs uncompressed.

Scores: measured on 300 × 240 pixels in the dark, close to the cut-out.

JPEG 95 is about as large as JXL 0.3, 90 as 0.5.

All JPEGs are 4:4:4.

**Click a picture to see it switch.**

<details>
<summary><b>+2 stops — “The Cake Wears the Crown”</b></summary>

<sub>Nikon D810 · 56 mm · f/11 · 1/125 s · ISO 1100 · flash</sub>

The black above the ribbon. From 0.5 on the grain is coarser and weaker.

[![A gold ribbon before black, 2 stops brighter](images/distances_cake.webp)](images/distances_cake_moving.webp)

▶ **[See it switch](images/distances_cake_moving.webp)** (animation, 1 MB) · <sub>[still](images/distances_cake.webp)</sub>

</details>

<details>
<summary><b>+3 stops — “Under the Eaves”</b></summary>

<sub>Nikon Z 8 · 50 mm · f/5.6 · 1/60 s · ISO 160</sub>

The dark below the eaves: the same up to 0.3. At 1 its grain is gone; JPEG 90 gets stains.

[![Temple eaves and a red lantern, 3 stops brighter](images/distances_temple.webp)](images/distances_temple_moving.webp)

▶ **[See it switch](images/distances_temple_moving.webp)** (animation, 1 MB) · <sub>[still](images/distances_temple.webp)</sub>

</details>

<details>
<summary><b>+4 stops — “Harvest Blue”</b></summary>

<sub>Nikon Z 7 · 180 mm · f/2.8 · 1/4000 s · ISO 64</sub>

The black at the top right and the paint: blurred from 0.5 on, greenish specks in JPEGs.

[![Dark parts of a harvester, 4 stops brighter](images/distances_harvester.webp)](images/distances_harvester_moving.webp)

▶ **[See it switch](images/distances_harvester_moving.webp)** (animation, 0.8 MB) · <sub>[still](images/distances_harvester.webp)</sub>

</details>

<details>
<summary><b>+5 stops — “Where the Path Bends”</b></summary>

<sub>Nikon Z 7 · 35 mm · f/9 · 1/125 s · ISO 64</sub>

Curled blades of grass in what looked black. The dark behind it: the same up to 0.1, blotched in JPEG 95 and 90.

JXL 0.3 and JPEG 100 score about the same, yet look different. The JXL is soft at the top; the JPEG has an even noise that you may find more natural, though part of it is not in the TIFF, and the file is three times as large. JXL 0.1 is closer than both.

[![Curled grass in the shade, 5 stops brighter](images/distances_grass.webp)](images/distances_grass_moving.webp)

▶ **[See it switch](images/distances_grass_moving.webp)** (animation, 1 MB) · <sub>[still](images/distances_grass.webp)</sub>

</details>

<details>
<summary><b>+6 stops — “Rust at the Anchor”</b></summary>

<sub>Nikon Z 7 · 35 mm · f/4.5 · 1/2000 s · ISO 64</sub>

0.05 is at its limit: only the blackest part differs, and you must look hard. 0.1 may still do. 0.3 is plainly blurred; JPEGs get grey patches.

[![A rusty anchor in the side of a ship, 6 stops brighter](images/distances_anchor.webp)](images/distances_anchor_moving.webp)

▶ **[See it switch](images/distances_anchor_moving.webp)** (animation, 0.9 MB) · <sub>[still](images/distances_anchor.webp)</sub>

</details>

<details>
<summary><b>+7 stops — “Before the City Wakes”</b></summary>

<sub>Nikon Zf · 70 mm · f/2.8 · 1/1600 s · ISO 100</sub>

A window in a wall that looked black. 0.05 looks like the TIFF, 0.1 is a touch smoother; at 0.3 the grain is gone. JPEGs turn the window green, with specks at 100 and blocks at 90. This photo has little grain; most hold less.

[![A dark window in a wall, 7 stops brighter](images/distances_towers.webp)](images/distances_towers_moving.webp)

▶ **[See it switch](images/distances_towers_moving.webp)** (animation, 0.8 MB) · <sub>[still](images/distances_towers.webp)</sub>

</details>

<details>
<summary><b>Black and white — “The Mountain Looks In”</b></summary>

<sub>Nikon Z 7 · 170 mm · f/16 · 1/60 s · ISO 64</sub>

A colour photo made black and white, its blue darkened. At 100%; each bar is another file. Above the snow: fine speckle at JPEG 100, blocks at 95.

[![Sky above a snowy mountain in five bars, each another file](images/distances_sky_bars.webp)](images/distances_sky_moving.webp)

▶ **[See it switch](images/distances_sky_moving.webp)** (animation, 0.3 MB)

</details>

## What deceives the eye

- **Cleaner is not better.** From 0.7 on, dark places can look cleaner than in the TIFF: their grain has vanished.
- **Sharper is not better.** Coarser grain is false texture, not detail.

← [JXL Photo](../README.md) · [All pages](README.md)

# JXL Color Internals

← [JXL Photo](../README.md) · [All pages](README.md)

*A technical page, for looking something up. You don't need it to use JXL Photo: [the guide to the window](window.md) is enough.*

Deep dive into how JPEG XL handles color management internally — XYB vs non-XYB,
ICC blobs vs native primaries, CICP encoding, and how to verify your files.

This is background reading. If a viewer shows colours or metadata you did not
expect, start with [messages.md](messages.md#colours-look-wrong);
for the reasons behind the toolkit's choices, see
[design_notes.md](design_notes.md).

---

## Table of Contents

1. [How JXL Stores Colorspace Information](#how-jxl-stores-colorspace-information)
2. [XYB Colorspace](#xyb-colorspace)
3. [ICC Blob vs Native Primaries](#icc-blob-vs-native-primaries)
4. [ICC Profile Preservation in This Workflow](#icc-profile-preservation)
5. [Primary Coordinates Reference Table](#primary-coordinates-reference-table)
6. [How to Verify Your Files](#how-to-verify-your-files)
7. [Troubleshooting Color Issues](#troubleshooting-color-issues)

---

## How JXL Stores Colorspace Information

JPEG XL uses two different methods depending on the encoding:

### Method 1: Native Primaries (most common for lossy)

```
Color space: RGB, Custom,
  white_point(x=0.345705, y=0.358540),
  Custom primaries:
    red(x=0.734698, y=0.265302),
    green(x=0.159600, y=0.840399),
    blue(x=0.036597, y=0.000106)
  gamma(0.555315) transfer function
```

**Pros:** Compact, efficient, mathematically precise
**Cons:** Loses ICC-specific metadata (TRC curves, copyright, device calibration)

### Method 2: ICC Blob (lossless — and LOSSY when the profile has no native form)

```
Color space: 940-byte ICC profile, CMM type: "KCMS"
```

**Pros:** Preserves exact original ICC with all metadata
**Cons:** Larger, ICC blob must be stored separately from image data

cjxl picks Method 1 only when the profile can be described natively (primaries +
white point + a standard transfer function: a pure gamma, sRGB, linear, PQ, HLG,
709, DCI). A profile whose curve is a table — eciRGB v2 (L* curve), ROMM RGB
with its linear toe, scanner LUT profiles — has no native form, so cjxl stores
the whole ICC **even in lossy mode**. What djxl then returns is very different;
see [Lossy JXL with an ICC blob](#lossy-jxl-with-an-icc-blob-what-djxl-returns-measured-2026-09-25).

---

## XYB Colorspace

XYB is JXL's internal colorspace for lossy encoding. It's based on:
- **X**: Luminance opponent (approximates human luminance perception)
- **Y**: Luminance channel (like Y in YCbCr)
- **B**: Blue-yellow opponent (chrominance)

Key characteristics:
- **LMS cone response modeled** — matches human visual system
- **Perceptually uniform** — equal steps appear equally different
- **Separates luminance from chrominance** — enables better compression

When you encode with `cjxl` (lossy), your RGB data is:
1. Converted to linear light (remove gamma)
2. Converted to XYB colorspace
3. Compressed using VarDCT
4. On decode: XYB → linear RGB → gamma-corrected RGB

The conversion is **mathematically reversible** with sufficient bit depth, but
lossy quantization in XYB space introduces the compression artifacts.

---

## ICC Blob vs Native Primaries

### The Problem: Lossy JXL Discards ICC Detail

When encoding **lossy** JXL (`d>0`), `cjxl` converts your ICC profile to native primaries:

```
Input:  ProPhoto RGB ICC (940 bytes, with Kodak TRC curves)
           ↓
cjxl:    Extracts primaries (R,G,B,W coordinates)
         Discards TRC curves and ICC metadata
           ↓
JXL:     "Custom primaries: red(x=0.7347,y=0.2653)..."
```

On decode with `djxl`:
```
JXL:     Native primaries
           ↓
djxl:    Creates generic ICC from primaries
           ↓
Output:  Generic RGB profile (628 bytes, auto-generated)
         (different TRC, no Kodak copyright, etc.)
```

### The Solution: XMP-Embedded ICC

This workflow solves the problem by embedding the original ICC as XMP metadata:

```
TIFF:   Original ICC (ProPhoto RGB)
           ↓
Encode: cjxl creates native primaries for image data
        + Original ICC base64-encoded in XMP
           ↓
JXL:    "Custom primaries" + XMP(dc:Relation="jxlphoto-iccprofile:AAADrE...")
           ↓
Decode: djxl generates generic ICC from primaries
        + Script extracts original ICC from XMP and replaces
           ↓
TIFF:   Original ICC restored (ProPhoto RGB, 940 bytes)
```

### Why TRC Curves Matter

**TRC (Tone Reproduction Curves)** define how digital values map to luminance.
A generic profile built from the primaries describes the same colours with a
standard curve, which can differ slightly from the original's (the illustration
below is not a measurement):

```
Generic profile:   digital value 16384 → "approximately 25% luminance"
Original profile:  digital value 16384 → the value its own curve gives
```

For casual viewing there is no visible difference. For a calibrated or
print-oriented workflow, the original profile is the right one to carry, which
is why the toolkit keeps it ([why](design_notes.md#the-original-icc-travels-in-the-xmp)).

---

## Lossy JXL with an ICC blob: what djxl returns (measured 2026-09-25)

**Short version:** for the common profiles (any pure gamma — ProPhoto, Elle's
LargeRGB g2.2, Adobe RGB, Wide Gamut, Melissa — plus sRGB, Rec.2020, DCI-P3)
nothing below applies: djxl returns the pixels in the original space, wide
gamut intact, and pasting the original ICC back onto the TIFF is correct. It is
only for profiles WITHOUT a native form (a table curve) that the lossy decode
changes space.

### What djxl does, per case

| JXL | djxl integer output (PNG/PPM) is in | Pasting the original ICC on it is |
|---|---|---|
| Lossy, native colour (Method 1) | the original space (djxl writes a synthetic ICC describing it) | **correct** |
| Lossless, ICC blob | the original space, pixels identical (0 differing pixels) | **correct** |
| Lossy, ICC blob | **linear sRGB** (`RGB_D65_SRG_Rel_Lin`) | **wrong** — colours completely off |

Same behaviour in libjxl 0.11.2, 0.12.0 and 0.13.0. The case is detectable from djxl
itself: `djxl in.jxl out.png --icc_out=out.icc --orig_icc_out=orig.icc` — the two
files are identical in the first two rows and different in the third.

### Wide gamut is kept in the JXL, but an integer decode clips it

Linear sRGB cannot hold colours outside sRGB without negative values, and an
integer PNG/TIFF has none. Measured on a 16 MP Capture One ProPhoto export
(9.6% of its pixels outside sRGB), encoded with a ROMM-with-toe profile at
d=0.05 and converted back correctly from djxl's integer output: **52.9 dB** on the
in-gamut pixels, **40.7 dB** on the out-of-gamut ones. The JXL itself lost
nothing: `djxl … out.pfm` (32-bit float) returns the negative values (9.4% of the
pixels). A correct decode of this case is therefore *float output + a colour
conversion from `--icc_out` to the original profile*, never an assignment.

### Real profiles, measured (1024 px crop of the same photo, d=0.05)

Error back in the photo's own Elle g2.2 space. "Assign" = paste the original ICC
on djxl's integer output (the toolkit's roundtrip decode); "convert" = float
output converted from `--icc_out` to the original.

| Profile | JXL stores | Assign | Convert |
|---|---|---|---|
| LargeRGB-elle-V4-g22, ProPhoto (Windows/Adobe, pure γ1.8) | native | 47.8 dB | 47.8 dB |
| Adobe RGB (1998), Wide Gamut RGB, Melissa RGB | native | 50.9 / 51.1 / 47.8 dB | same |
| sRGB (two profiles), Rec.2020, DCI-P3 | native | 49.0 / 50.4 / 51.0 dB | same |
| eciRGB v2 (v2 and v4 profiles) | **ICC blob** | **23.6 dB** | 51.2 / 48.0 dB |
| Epson Perfection V800 scanner (SFprofR/SFprofT) | **ICC blob** | **20.8 / 20.4 dB** | 30.3 / 28.5 dB¹ |
| ROMM RGB with the linear toe (test profile) | **ICC blob** | **15.4 dB** | 48.9 dB |

¹ Converting a camera photo *into* a scanner input profile is lossy on its own;
the absolute number says little, the gap between the columns is the point.

Pure gamma or table curve also does **not** matter for compression: the same
photo as Elle g2.2 and as ProPhoto γ1.8 gave byte-for-byte the same size and the
same PSNR at d=0.05, 0.1 and 1.0 (XYB linearises the input first). There is no
quality reason to convert a pure-gamma ProPhoto TIFF to a g2.2 profile before
encoding.

### How the toolkit copes today

`jxl_tiff_encoder.py`'s default `ICC_PNG_STRATEGY = "cautious"` test-encodes
each new profile. For eciRGB v2 and the Epson scanner profiles it decides
**skip**: the pixels are encoded as if they were sRGB, so the JXL is native
(sRGB-tagged), the decode returns the original numbers, and the roundtrip is
correct (measured 57.3 / 56.4 dB, same-space numbers). The price is that the
JXL itself displays with wrong colours in viewers, because it says sRGB.

**Fixed (2026-09-26, bug #437):** the decode now detects the case from djxl
itself — `--icc_out` and `--orig_icc_out` on the same decode differ ONLY here
— and takes the float path: `djxl … out.pfm --icc_out=…`, then ImageMagick
converts from djxl's linear sRGB to the original profile (the "Convert"
column above; alpha, which is not colour-managed, comes from the integer
decode). The same rule sits in the recompressor's and the transcoder's
derivative paths: the intermediate is the float PFM with djxl's own profile
assigned, and a "keep the source space" derivative is CONVERTED back to the
original ICC rather than re-assigned linear sRGB. The encoder's cautious test
checks the same condition and refuses "embed" for a lossy ICC blob whatever
the brightness ratio. Without ImageMagick on PATH the decode of such a file fails
closed with an error — a wrong-colour TIFF is never written. A grey master
with a table-curve grey profile behaves the same (djxl returns linear grey):
every path converts it back to the file's own grey profile, never to an RGB
`--output-icc` (bug #438).

The transcoder's delete gate meets the same case from the other side. A lossy JXL made from a JPEG or PNG that keeps its source's profile as an ICC blob decodes to linear sRGB, so a direct comparison with the source would call it another picture and the source would never be deleted (3 of 80 test files). The gate converts the decode to the source's profile with littleCMS (the profile's raw bytes, through imagecodecs) and compares then, 40-46 dB in the check that measured it; if the conversion fails, the source is kept. The metadata check reads such a profile back from the codestream with `djxl --orig_icc_out` and compares it byte for byte.

### Why the fix goes through a float decode (the plain version)

A lossy JPEG XL never stores the pixels in the original colour space. cjxl
converts them to the format's internal space (XYB) and records what the
original was; djxl has to convert back on the way out.

- **Profile with a native form** (pure gamma, sRGB, Adobe RGB, Rec.2020…): the
  space fits the format's compact description, djxl converts back to it on its
  own, and pasting the original ICC on the output is correct.
- **Table-curve profile:** there is no compact description, so cjxl stores the
  whole ICC as an attachment. djxl does not apply an arbitrary ICC itself (that
  takes a colour-management engine); it hands the pixels back in a space it can
  produce — **linear sRGB** — and says so in `--icc_out`. The old bug was
  ignoring that and pasting the original ICC on numbers that are in another
  space.

Why not just convert djxl's 16-bit PNG? **Gamut.** The master is in a large
space (ProPhoto), sRGB is small, and a saturated ProPhoto green written in sRGB
coordinates is something like R = −0.3, G = 1.2: valid numbers, just outside
0–1. An integer PNG/TIFF can only hold 0–1, so those values are clipped *when
the file is written*, before any conversion can bring them back. A **PFM** is a
plain 32-bit-float image format and keeps −0.3 and 1.2 as they are:

```
JXL ──djxl──► PFM float, linear sRGB (values outside 0–1 preserved)
                    │
        magick: assign djxl's linear-sRGB profile,
                convert to the original profile (ROMM, eciRGB…)
                    │
                    ▼
        pixels back in the master's space, all inside 0–1 again
```

On the way back to ProPhoto, the "impossible" sRGB green is a valid colour
again. Measured (2026-09-25): the whole photo comes back at **51.9 dB** — the
same as a native-profile file — and the 9.4% of out-of-sRGB pixels at
**47.3 dB**, against 40.7 dB for the same conversion from the clipped PNG and
15.4 dB for the old paste-the-ICC behaviour.

In practice:

- **It only costs where it is needed.** The detection is free: the djxl call
  that already existed gained `--icc_out`/`--orig_icc_out`, and the two profiles
  differ only in this case. Only then does a second decode to PFM run. Files
  with a native profile go through exactly the old path (the tests pin their
  derivatives byte-identical to the pre-fix code).
- **Alpha:** a PFM has no alpha channel. The decoder takes the alpha from the
  first, integer decode (alpha is not colour-managed); the derivative paths
  refuse the file instead of dropping the channel.
- **Grey:** djxl writes a one-channel PFM, converted back to the file's own grey
  profile.
- **No ImageMagick:** the decoder stops with an error instead of writing a
  wrong TIFF, and the delete gate never removes the JXL.
- **New files rarely land here:** the encoder's cautious test now refuses to
  embed such a profile in a lossy JXL and picks "skip", which already decoded
  correctly. The float path exists mainly for JXLs already in an archive.

---

## ICC Profile Preservation

### How It Works

The encoder writes the TIFF's profile, byte for byte and base64-encoded, into
the JXL's XMP; the decoder's Roundtrip mode puts it back (converting the pixels
first when djxl returned them in another space: the float path above). The JPEG transcoder does the same for a lossy JPEG or PNG whose profile cjxl turned into its own colour description (sRGB, Display P3, a grey gamma), so that an export or a decoded TIFF gets the original bytes back and not djxl's equivalent profile; the recompressor does it for a derivative or re-encode of a lossless JPEG archive whose profile lives only in its codestream. Why it
is built this way: [design_notes.md](design_notes.md#the-original-icc-travels-in-the-xmp).
Every field, and what it reveals:
[metadata_written.md](metadata_written.md#the-icc-copy-jxlphoto-iccprofile).

### Storage Locations

| Location | Content | Visibility |
|----------|---------|------------|
| JXL codestream | Native primaries (lossy), or the ICC itself (lossless) | Internal |
| XMP dc:Relation | `jxlphoto-iccprofile:<base64>`, the original profile. Files written by v2.18.x or older keep it in `xmp:CreatorTool` as `ICC:<base64>`: still read, and a new encode moves it | exiftool; not shown in Explorer |
| XMP xmpMM:History | The encode record (`gen=1 \| cjxl d=0.1 e=7`). Files written by v2.23.x or older keep it in `dc:Description` | exiftool; `--encode-tag comment` or `title` adds a copy Explorer shows |

---

## Primary Coordinates Reference Table

Common colorspaces and their CIE 1931 xy chromaticity coordinates:

| Colorspace | White Point | Red Primary | Green Primary | Blue Primary | Gamma |
|------------|-------------|-------------|---------------|--------------|-------|
| **sRGB** | D65 (0.3127, 0.3290) | (0.6400, 0.3300) | (0.3000, 0.6000) | (0.1500, 0.0600) | ~2.2 |
| **Adobe RGB 1998** | D65 (0.3127, 0.3290) | (0.6400, 0.3300) | (0.2100, 0.7100) | (0.1500, 0.0600) | 2.2 |
| **ProPhoto RGB** | D50 (0.3457, 0.3585) | (0.7347, 0.2653) | (0.1596, 0.8404) | (0.0366, 0.0001) | 1.8 |
| **DCI-P3** | DCI (0.3140, 0.3510) | (0.6800, 0.3200) | (0.2650, 0.6900) | (0.1500, 0.0600) | 2.6 |
| **Rec. 2020** | D65 (0.3127, 0.3290) | (0.7080, 0.2920) | (0.1700, 0.7970) | (0.1310, 0.0460) | Various |
| **Display P3** | D65 (0.3127, 0.3290) | (0.6800, 0.3200) | (0.2650, 0.6900) | (0.1500, 0.0600) | ~2.2 |

### Detecting Colorspace from Primaries

To identify a colorspace from JXL primaries:

```python
def detect_colorspace(red_x, green_x, blue_x):
    if abs(red_x - 0.7347) < 0.01:
        return "ProPhoto RGB"
    elif abs(red_x - 0.6400) < 0.01:
        if abs(green_x - 0.2100) < 0.01:
            return "Adobe RGB"
        return "sRGB"
    elif abs(red_x - 0.6800) < 0.01:
        return "DCI-P3 / Display P3"
    elif abs(red_x - 0.7080) < 0.01:
        return "Rec. 2020"
    return "Unknown / Custom"
```

---

## How to Verify Your Files

### Check JXL colorspace:

```powershell
jxlinfo -v photo.jxl
```

Look for:
- `"ICC profile"` → in a lossless file: the original profile, preserved. In a lossy one: the decode needs a conversion, see above
- `"Custom primaries"` → Converted to native primaries

### Check ICC in JXL:

```powershell
# The profile in the image data: jxlinfo shows its size, djxl writes it out (ExifTool does not see it)
jxlinfo photo.jxl
djxl photo.jxl x.png --orig_icc_out=profile.icc

# XMP-embedded ICC (this workflow; files up to v2.18.x: "ICC:" in XMP-xmp:CreatorTool)
exiftool -XMP-dc:Relation photo.jxl | findstr "jxlphoto-iccprofile:"

# Encode record (xmpMM:History since v2.24.0; dc:Description before)
exiftool -XMP-xmpMM:HistoryParameters photo.jxl
```

### Check ICC in TIFF:

```powershell
# Full ICC info
exiftool -ICC_Profile:All photo.tif

# Just the description
exiftool -ProfileDescription photo.tif

# Check for preview (multiple pages)
tiffinfo photo.tif
```

### Compare original vs round-trip:

```powershell
# Original TIFF
exiftool -ProfileDescription -ProfileCopyright original.tif

# Round-trip TIFF
exiftool -ProfileDescription -ProfileCopyright roundtrip.tif

# Should match exactly if ICC preservation worked
```

---

## Troubleshooting Color Issues

When colours look different after a round trip, a viewer shows "sRGB" for a
wide-gamut file, or a calibrated monitor shows a muted image, the checks and
the explanations of each viewer's behaviour are in
[messages.md](messages.md#colours-look-wrong). The commands to
check a file yourself are under [How to Verify Your Files](#how-to-verify-your-files).

---

## Further Reading

- [libjxl documentation](https://github.com/libjxl/libjxl)
- [ICC Specification](https://www.color.org/icc_specs2.xalter)
- [CIE 1931 Color Space](https://en.wikipedia.org/wiki/CIE_1931_color_space)
- [XYB Colorspace technical paper](https://arxiv.org/abs/1908.03557)

---

*This document is part of the JXL-TIFF-JPEG Converter project.*
*For usage instructions, see [README_jxl_tiff_encoder.md](README_jxl_tiff_encoder.md) and [README_jxl_tiff_decoder.md](README_jxl_tiff_decoder.md).*

← [JXL Photo](../README.md) · [All pages](README.md)

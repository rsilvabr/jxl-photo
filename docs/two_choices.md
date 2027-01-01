# Two choices before you convert

**English** · [Português](two_choices.pt-BR.md) · [日本語](two_choices.ja.md)

← [JXL Photo](../README.md) · [All pages](README.md)

*Two minutes. They decide what you can still do with your photos later.*

**The short answer:**

- Export **TIFF, 16-bit, ProPhoto** ([which one](#which-prophoto)).
- Convert at distance **0.1**.
- **If you export JPEGs:** sRGB or Adobe RGB, never ProPhoto. Quality 90 to 95 is enough: 100 is far larger for hardly anything. They are kept as they are, only smaller.

## 1. What to export

**Why ProPhoto.** You may want to change the white balance later: it was wrong, or you want it warmer or cooler. sRGB cuts strong colours off when the file is saved, and they do not come back. Here the yellow flowers turn beige, the snow greenish:

![A snowy mountain behind yellow flowers, saved too yellow; corrected from the ProPhoto TIFF the flowers are yellow and the snow white, from the sRGB TIFF beige and greenish](images/which_tiff_space.jpg)

All three are 16-bit TIFFs, nothing is compressed: only the colour space differs. An extreme case: a small change shows little.

<a id="which-prophoto"></a>
**Which ProPhoto.** *ProPhoto RGB*, among the colour spaces your program offers for an export, is fine.

Its gamma is 1.8 (most colour profiles: 2.2), which some programs do not expect. And a few programs bring a ProPhoto that is straight near black (a *linear toe*). JXL Photo gives such a TIFF back as it was, but its JXL shows wrong colours in other programs.

[LargeRGB-elle-V2-g22](https://github.com/ellelstone/elles_icc_profiles/blob/master/profiles/LargeRGB-elle-V2-g22.icc) by Elle Stone avoids both: the same range of colours, with gamma 2.2, down to black. Download it, right-click, *Install profile*, and choose it for the export, if your program takes other profiles ([about her profiles](https://ninedegreesbelow.com/photography/lcms-make-icc-profiles.html)). The JXL is as small and as good.

**Why 16 bits.** ProPhoto is wide and needs them. The moon was saved in colour. Later, from each file: turned into black and white, the sky brightened, more contrast. The JPEG in ProPhoto breaks into broad rings, in sRGB far less, the JPEG XL files (JXL) not at all:

![The moon in colour as it was saved, then in a grey sky: smooth from the TIFF (5.8 MB), JXL 0.1 (174 KB) and JXL 0.3 (46 KB), with broad rings from JPEG 100 in ProPhoto (413 KB), with a fine speckle from JPEG 100 in sRGB (524 KB)](images/which_tiff_bits.webp)

**The files are this small because the sky is smooth and the noise is gone.** Most photos shrink to about a ninth at 0.1.

**Keep a JPEG in sRGB or Adobe RGB:** its 8 bits are too few for ProPhoto.

## 2. Which distance

The distance is how far the result may be from the original.

| Distance | For | The file, against the TIFF |
|---|---|---|
| 0 | What has to be identical | about two thirds |
| **0.1** to 0.3 | What you keep | a ninth to a 15th |
| 0.5 to 1 | Copies to look at | a 25th to a 50th |

**0.1 is the recommendation:** you can brighten a photo by 4 stops and it stays close to the TIFF, even enlarged to 200 %. At 0.3 by 2 to 3, in a file about as large as a JPEG 95. **Beyond that it changes slowly:** a difference begins to show, close up, in the darkest part.

Each bar from another file, edited. Look at the sky:

[![Sky above a snowy mountain in five bars: smooth from the TIFF, JXL 0.1 and JXL 0.3, a fine speckle at JPEG 100, blocks at JPEG 95](images/distances_sky_bars.webp)](distances.md)

[Every distance](distances.md)

**Film scans** that the program recognises are kept without loss ([why](film_scans.md)).

**Not sure?** 0.1, and keep the TIFFs until you have seen a few.

Next: [your first conversion](start.md).

← [JXL Photo](../README.md) · [All pages](README.md)

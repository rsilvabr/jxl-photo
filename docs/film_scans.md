# Why film scans are kept lossless

**English** · [Português](film_scans.pt-BR.md) · [日本語](film_scans.ja.md)

← [JXL Photo](../README.md) · [All pages](README.md)

*In short: a finished photo can take a little loss, and nobody will see it. A scanned negative is not a finished photo: it still has to be inverted, and that brings out what the compression did. The scan is also the only digital original there is. So jxl-photo keeps film scans without any loss, whatever distance the other photos get.*

## A finished photo: distance 1 is already hard to tell apart

The distance is how far a JPEG XL may be from the original: 0 is identical, and a higher number gives a smaller file.

For a photo that is only looked at, distance 1 is already hard to tell apart from the original. What changes is the fine grain, and it takes a strong zoom to find it, sometimes a brightened picture too. Masters get more room than that, because they may be edited again:

| Distance | For a finished photo |
|---|---|
| `0.05` | extra caution: what jxl-photo's author uses for every photo |
| `0.1` | the recommendation for masters: no difference in normal use, and smaller files |
| `0.7` to `1` | copies to look at |

The tests behind this, a hard edit included: [grain, after heavy editing and as it is](file_sizes.md#grain-after-heavy-editing-and-as-it-is).

## A negative: the damage shows after the inversion

![Above, a colour negative and the finished photo made from it: red tulips, a pond with a wooden bridge, a pale sky. A small frame marks the top of a tall tree. Below, its branches, enlarged five times, from the negative kept at distance 0, 0.1 and 0.3. At 0.3 the grain is gone between the branches, and the edges of small blocks show.](images/film_negative_distances.jpg)

*Fujifilm Superia 800, a 35 mm film, scanned as a negative. The negative was compressed first and inverted afterwards. JPEG XL files of 125, 18 and 7 MB. Below is the little frame at the top of the tree, enlarged five times.*

JPEG XL saves space where the eye is least likely to notice: above all in the dark parts. For a photo that is right. But in a negative, the dark parts are the **light parts of the photo**: the sky, snow, a white wall. The encoder cannot know that. It throws away what nobody would see in the dark, and then the inversion turns the dark into light and stretches it, and there it is, in the brightest, smoothest places of the picture.

Measured on another colour negative, a Fujifilm 160, with a plain inversion (mean error, on a scale of 0 to 255):

| Distance | Seen in the negative | In the light parts of the photo | In its dark parts |
|---|---|---|---|
| `0.05` | 0.6 | 4.1 | 0.9 |
| `0.1` | 0.7 | 4.7 | 1.1 |
| `0.3` | 0.8 | 5.2 | 1.6 |

In the light parts the error became about seven times as large. To the eye:

- **`0.3` was bad every time.** The grain gives way to patches of odd colours, and the edges of small blocks show.
- **`0.1` looked fine,** and `0.05` looked safe: no damage to be seen.

**That is too close to trust.** Between a file that looks perfect and one with plain damage there is only the step from 0.1 to 0.3, and that was on good scans. Where exactly the damage begins, and how far a darker scan or a harder edit moves it, would take much deeper tests than these. Until somebody has made them, "0.1 looked fine" is not a reason to give up the only scan. So film is kept without loss.

## A scan that came out too dark

It takes no difficult film and no mistake with the camera. An ordinary day is enough: the scans come out a little dark, and nobody scans the roll again for that. There is no need to. In a 16-bit TIFF the scanner's own noise lies far below the grain, even after the inversion and the curves, so the picture can be brought back whole.

Unless it was compressed in between. Here the scan above was made two stops darker on the computer, compressed, and brought back:

![Six enlarged views of the same branches against a pale sky. Above, the negative as it was scanned, at distance 0, 0.1 and 0.3. Below, the same negative scanned too dark and adjusted in post: brought back to the right brightness, inverted and finished like the one above. Without loss both look the same. At 0.1 the dark one shows small blocks; at 0.3 it is full of coloured patches and hard edges.](images/film_dark_scan.jpg)

- **Without loss** the dark scan comes back like the good one: no difference to be seen.
- **At `0.1`,** fine on the good scan, the dark one already shows blocks and patches of colour, about as strong as the good one at 0.3.
- **At `0.3`** it is ruined.

The darker a scan lies, the more of the photo's light is in the part JPEG XL treats as unimportant. **And nothing says so.** The compressed negative looks right, no program complains, and the damage is found on the day somebody inverts it, perhaps years after the TIFF is gone.

## What was not tested

These were the negatives at hand, not a study. How hard a scan is worked on later depends on things that were not tried one by one:

- a linear scan, or one with a gamma curve;
- how strong the orange of the film is in the scan, and whether the scanner took it out;
- the light of the scanner, whiter or yellower;
- films that need a steeper curve by themselves.
- **film that was over- or underexposed.** The picture then lies in a narrow part of the film's range, and it takes a strong curve to spread it out again, which spreads any loss with it. Overexposed film is probably the worse of the two: the negative is dense, so the scan is dark, where JPEG XL saves the most, and the light parts lie on the shoulder of the film's curve, pressed together.

So there is no promise that 0.1, or even 0.05, is enough for every negative. A scan that came out dark is reason enough.

## The scan is the raw file

- **A digital photo has its RAW,** and the editing program keeps the edits. If an export turns out badly, it is exported again.
- **A film has only the scan.** The film itself fades and gets scratched, scanning takes long, and the scanner may be gone by then. The scan is the digital original.

Lossless costs space, and not a little: 125 MB instead of 18 for the photo above. It buys never having to wonder. That is the whole reason for the rule.

The rule holds for finished scans too, slides and inverted negatives: often they are the only copy left.

## How a scan is recognised

A TIFF counts as a film scan if it names a scanner program (SilverFast, VueScan, Epson Scan and others), if it has an infrared channel, or if it names neither a program nor camera data. The last is a guess, and the window then says "treated as". A scan that an editor saved again, without the infrared channel, can pass for an ordinary photo and gets the distance you chose: look at the count in *Photos* first, and convert such a folder with distance 0.

## If you decide otherwise

These are options of the scripts. The window keeps scans without loss, unless you change *Film scans* under *More options*, or the scripts' settings file gives them another distance; then it says so.

- **Every scan like the other photos:** `--scan-distance same`, or a number of its own, such as `--scan-distance 0.05`.
- **Only the raw ones without loss,** finished scans like the other photos: `--scan-scope raw`.
- **The rule in every detail:** [film scans are archived lossless](README_jxl_tiff_encoder.md#film-scans-are-archived-lossless-scan_distance).
- **What it costs:** [sizes of 13 scans at every distance](file_sizes.md#film-scans).

Finished scans at `0.1` are a fair choice where space is short. For a negative that still has to be inverted, think twice.

← [JXL Photo](../README.md) · [All pages](README.md)

# Compare: what each quality does to your photo

← [JXL Photo](../README.md) · [All pages](README.md) · [The window](window.md)

Compare converts one photo for real and lays the result over the original. Nothing you do here changes a file.

![Compare: a tree frog, split, the original on the left and distance 0.1 on the right; beside it the size at each distance](images/compare.jpg)

## Distance

**A line at the top names the kind of photo and what is recommended for it,** such as *JPEG · recommended: 0, lossless* or *TIFF, 16-bit · recommended: 0.1 · 0.05 for extra care, 0.3 for less space*. In the list a green mark, *recommended*, stands beside that step. For a JPEG it is filled: there is seldom a reason for another step. For a TIFF it is only an outline: 0.05, 0.1 and 0.3 are all fit for masters, and it is your choice how much room they may take. A JPEG XL has no recommendation.

The number you choose is called **distance**: how far the result may be from the original. 0 is identical. A higher number gives a smaller file, further from the original.

| Distance | Name in the window | Good for |
|---|---|---|
| 0 | Lossless | Film scans, and what must come back exactly |
| 0.05 | Extra-fine masters | The closest a lossy file gets |
| 0.1 | Masters | Recommended for masters of 16-bit TIFFs. The program starts here |
| 0.3 | Near master | Where space is short: a master with less room for editing, 2 to 3 stops |
| 0.5 | Visually lossless | Finished photos and large prints |
| 0.7 | Balanced | A lighter copy that keeps the grain |
| 1 | Excellent quality | A copy to look at; very fine grain gets a little smoother |
| 2 | High quality | The phone, the web, sending |
| 5 | Medium quality | When only the size counts: the loss is plain to see |

![The skin below the eye at 300 %: the original with 254 MB, distance 0.1 with 22 MB, 2 with 1.5 MB, 10 with 280 KB](images/steps.jpg)

![Compare with a JPEG: 0, lossless, is recommended and makes it 20 % smaller](images/compare_jpeg.jpg)

**A JPEG** opens at 0, *Lossless*: the same JPEG, 12 to 20 % smaller, and it can come back byte for byte. The steps below stand under *Compress again, with more loss*: 0.5 (*Looks the same as the JPEG*), 1, 2, 5, 10 and 15 (*Very low quality*). That is worth it only for a heavy JPEG, and only if you can do without the way back:

| The JPEG | At 0 | At 0.5 | At 1 |
|---|---|---|---|
| quality 100 | 88 % of its size | 28 % | 17 % |
| quality 80 | 83 % | **121 %: larger** | 91 % |
| quality 60 | 83 % | **150 %: larger** | 118 % |

(Eight photos, each made into JPEGs from its 16-bit TIFF.) A light JPEG has lost much already, and its faults cost room when they are compressed again. The size beside each step shows how it is with your photo.

**A lossy JPEG XL** has a list of its own too, from 0.3 up to 15, because the closest steps would only make a larger file.

*Exact distance* takes any other value, up to 25. The menu (`jxl-photo-cui`) uses other words for some steps: there, 0.7 and 1 are the ones called "visually lossless".

A **master** is the file you keep as the best version of a photo, and make copies from. 0.1 is enough for one: after a hard edit its grain looked like the lossless file's at 100%, and differed slightly only at 300% and more. 0.05 closes that gap too, for about a third more space. Up to 0.3 a JPEG XL is still a master, with less room for editing; above that it is a good copy. *Free up space* takes the TIFFs of masters up to 0.1 only.

Under *More options* is **effort**, from 1 to 9: how long the program tries. Higher is slower and a little smaller. 7 is a good balance.

## Look

- **Hold** (the usual one): hold the mouse button down on the photo for the original, let go for the result. Drag to move, turn the wheel to zoom.
- **Split**: the original on the left, the result on the right, with a line you drag.
- **Difference**: not the photo, only what changed. *Where it shows* marks the places an eye would find; *Raw* is the plain difference between the pixels, made stronger. Much of what *Raw* shows no eye can see.
- **Several**: the same place in several files side by side, see [below](#several-side-by-side).

Judge at **100%**: one pixel of the photo on one pixel of the screen. At 200% or 400% you see things nobody sees in the photo.

**Show me the worst part** goes to the place where the change is easiest to see. Press again for the next one, up to eight. If you cannot see it there, you will not see it elsewhere.

## The verdict

At the bottom right is a sentence about the whole photo, such as *Can't be told apart at 100%, even switching quickly between the two*. It comes from SSIMULACRA 2, a measure by the authors of JPEG XL, taken at the worst place that was found:

| Lowest score | Means |
|---|---|
| 90 or more | You can't tell them apart, even switching quickly |
| 80 to 89 | No difference side by side; switching between the two may show it |
| 70 to 79 | Hard to notice without comparing |
| Below 70 | It can be seen at 100% |

It can be wrong. Your own eye at the worst part decides.

**Mark an area** if one part matters to you, a face for example: it gets a verdict of its own.

**Try it blind** shows the same place eight times under the names X and Y, and asks which is the original. Half a minute tells you what your eyes really see. Seven or eight right is not luck; around four is. The result is noted beside the verdict and changes nothing else.

## Will it stand an edit later?

![Two dark places of a photo, brightened, from the TIFF to distance 5: the grain goes little by little](images/cake_shadows.webp)

**+2 stops** and **Shadows** brighten both sides in the same way, one alone or both together, from the photo's 16-bit data. The small arrow beside the first one changes it to **+4** or **+6 stops**. That brings out what compression did in the dark parts, where an edit would find it. The verdict does not count this.

At +4 and +6 most of a normal photo turns white, and hardly any edit goes that far: a difference there is no reason against a file. **Show me a hard place** takes the place of the worst part while one of these is on. It goes to a dark place with fine detail, where a loss shows first.

In the dark the difference begins early, long before you see it in the photo as it is. The example has both on, a strong edit: at 0.05 and 0.1 the grain is still whole, at 0.2 it begins to go in the darkest place (A), but nothing there draws the eye. Beyond that small squares appear; at 0.5 they are plain, and at 1 whole blocks show, in a file that looks perfect until somebody edits it. So keep what you may still edit at 0.1 or below, and use the higher steps for copies. More places like these, at every distance and beside a JPEG: [what each distance does, in pictures](distances.md).

## Several, side by side

**Several** (V) shows one place of the photo in up to nine pictures: the original, JPEG XL at 0.05, 0.1, 0.3, 0.5, 1 and 2, and a JPEG at quality 100. All move and zoom together. If the whole photo was on the screen, it goes to the place where a loss shows first.

![Several at 200 %: the eye of a tree frog in eight pictures, each with its size, from the original with 254 MB to distance 2 with 1.5 MB, and a JPEG 100 with 39 MB](images/several.jpg)

![Several at 200 %, with +2 stops and Shadows on: the rim of a glass dish and the dark behind it. 0.05 (33 MB) and 0.1 (24 MB) look like the brightened original (189 MB); the grain is a little coarser at 0.3 and 0.5, smeared at 1 and gone at 2; the JPEG 100 (39 MB) is browner, with dark specks](images/several_edit.jpg)

As they are, in the first picture, you would hardly tell the eight apart, the JPEG included. An edit shows more: in the second, **+2 stops** and **Shadows** are on, a strong edit, in the photo of the cake above, at the place the view went to by itself. At 0.05 and 0.1 the dark still looks like the brightened original. At 0.3 and 0.5 its grain is a little coarser (open the picture to see it), at 1 it is smeared, at 2 it is gone. The JPEG 100, made in sRGB with 8 bits, is larger than 0.1, and yet its dark turned browner, with dark specks. Without the two buttons you would hardly tell them apart here either.

- Hold one: its original, at the same place. Space: all of them.
- Click one: that distance is chosen, as in the list. The chosen one has an amber frame; one that is not among them joins.
- Press a name for another distance there, a JPEG 95 or 90, or to take it out; *Add another* adds one, up to twelve. Your set is remembered.
- **One at a time** (L, or a double click): one fills the place, ← and → change it at the same spot. Switching shows more than looking side by side.
- With **+2 stops** or **Shadows** on, each name says how bright it is, and the original is there twice: *as it is*, and as bright as the others.

**Without the names** (B) mixes them up and only numbers them, the original once more among them. Click away what looks worse than the first, then see the names. If you clicked the hidden original away too, the difference does not tell which one is better there. The test of eight rounds stays beside the verdict: it asks about one distance, and tells luck from seeing.

**Save** (Ctrl+S) writes what you see as one PNG, with names and sizes, and the whole photo small beside it if you like. The photo's name, folder, camera and date are not in it. Windows asks where; it never takes the place of a photo, only of an older comparison.

The JPEG is made from your photo for this: sRGB, 8 bits, its colours not reduced (4:4:4). A small window shows six pictures. A photo that is a JPEG or a lossy JPEG XL gets the steps of its own list, and no JPEG.

Until a file is finished, only the part you see is compressed, by the same program at the same distance. It can differ a little from the file, by about as much as the file differs from the photo at the most; the finished file takes its place. Zoomed far out, only finished files are shown, one after the other when little memory is free.

## The sizes

Under the list you see the size of the original, the size of the result, and, with several photos, an estimate for all of them. The estimate comes from small samples of up to six photos.

The sizes in the list are worked out by themselves, several at once on a computer with many cores. Until one is there, the list says **about** how large it will be, in a quieter colour: an estimate from strips across the photo, mostly within 2 %, for a few photos 10 to 20 % off. A small computer shows only these, and makes the distance you choose; *Work out all* makes the others. A TIFF with infrared or transparency gets no estimate.

Sometimes a step gains nothing, and the window says so:

- **A JPEG.** What a JPEG has lost does not come back. Step 0 keeps the very same JPEG in a smaller file; a low distance often makes a larger one.
- **A JPEG XL.** It is compressed already. *Convert leaves this file as it is* means that another file would be larger or worse, never better.
- **A film scan, or an 8-bit TIFF up to 0.1.** You can look at any distance, but Convert makes a lossless master of it.

For a JPEG XL, *How this JXL was made* tells its distance, how many times it was compressed with loss, and whether its first original was a TIFF or a JPEG. A tick with *The picture data is as it was written* means that nothing has changed the picture since.

## This photo, Resized, The folder

- **This photo**: one photo in full size.
- **Resized**: the photo as a smaller copy, in sRGB and sharpened. Size and sharpening are the same setting as in Convert. *Hold shows it without sharpening* lets you see what the sharpening does. The "original" here is the same copy without loss. Compare shows copies in sRGB only, also when Convert is set to other colours.
- **The folder**: twelve photos that differ as much as possible, each at its hardest place. It is the quickest way to choose one distance for a whole folder. The picture shows distance 2, where the loss begins to show; at 0.1 there is little to see. Hold a photo for its original; a click opens it at that place. *Choose 12 others* takes other photos.

![The folder: twelve photos at their hardest places, at distance 2](images/folder.jpg)

The folder's scores can be a little kinder than the verdict of the whole photo. For JPEG XL files it shows every distance, also one at which Convert would leave them alone; Convert then says so at the end.

The button at the bottom takes the distance to [Convert](window_convert.md).

## Keys

| Key | Does |
|---|---|
| Space or O | The original, while you hold it; O keeps it on |
| H, S, D | Hold, Split, Difference; D again changes between its two views |
| V | Several side by side. There Tab goes from one to the next, Enter chooses it, Delete takes it out, L shows one at a time, B hides the names, Ctrl+S saves |
| 0, 1, 2, 4 | The whole photo, 100%, 200%, 400% |
| W, Shift+W | The next worst part, the one before |
| [ and ] | One step of distance down, up |
| M | Mark an area; Esc cancels |
| P | +2 stops, Shadows, both, none |
| Shift+P | +2, +4 or +6 stops |
| G | The folder, and back |
| B | Try it blind |
| Ctrl+Left, Ctrl+Right | The photo before, the next one |

← [JXL Photo](../README.md) · [All pages](README.md) · [The window](window.md)

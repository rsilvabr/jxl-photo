# Compare: what each quality does to your photo

Compare converts one photo for real and lays the result over the original. Nothing you do here changes a file.

![Compare: a tree frog, split, the original on the left and distance 0.1 on the right; beside it the size at each distance](images/compare.jpg)

## Distance

**A line at the top names the kind of photo and what is recommended for it,** such as *JPEG · recommended: 0, lossless* or *TIFF, 16-bit · recommended: 0.1 · 0.05 for extra care, 0.2 for less space*. In the list a green mark, *recommended*, stands beside that step. For a JPEG it is filled: there is seldom a reason for another step. For a TIFF it is only an outline: 0.05, 0.1 and 0.2 are all fit for masters, and it is your choice how much room they may take. A JPEG XL has no recommendation.

The number you choose is called **distance**: how far the result may be from the original. 0 is identical. A higher number gives a smaller file, further from the original.

| Distance | Name in the window | Good for |
|---|---|---|
| 0 | Lossless | Film scans, and what must come back exactly |
| 0.05 | Extra-fine masters | The closest a lossy file gets |
| 0.1 | Masters | Recommended for masters of 16-bit TIFFs. The program starts here |
| 0.2 | Near master | Where space is short: after a heavy edit the grain may differ a little from the original's |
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

**A lossy JPEG XL** has a list of its own too, from 0.2 up to 15, because the closest steps would only make a larger file.

*Exact distance* takes any other value, up to 25. The menu (`jxl-photo-cui`) uses other words for some steps: there, 0.7 and 1 are the ones called "visually lossless".

A **master** is the file you keep as the best version of a photo, and make copies from. 0.1 is enough for one: after a hard edit its grain looked like the lossless file's at 100%, and differed slightly only at 300% and more. 0.05 closes that gap too, for about a third more space. Above 0.1 a JPEG XL is a good copy, not a master, also at 0.2: keep the original file too.

Under *More options* is **effort**, from 1 to 9: how long the program tries. Higher is slower and a little smaller. 7 is a good balance.

## Look

- **Hold** (the usual one): hold the mouse button down on the photo for the original, let go for the result. Drag to move, turn the wheel to zoom.
- **Split**: the original on the left, the result on the right, with a line you drag.
- **Difference**: not the photo, only what changed. *Where it shows* marks the places an eye would find; *Raw* is the plain difference between the pixels, made stronger. Much of what *Raw* shows no eye can see.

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

**+2 stops** and **Shadows** brighten both sides in the same way, one alone or both together, from the photo's 16-bit data. That brings out what compression did in the dark parts, where an edit would find it. The verdict does not count this.

In the dark the difference begins early, long before you see it in the photo as it is. The example has both on, a strong edit: at 0.05 and 0.1 the grain is still whole, at 0.2 it begins to go in the darkest place (A), but nothing there draws the eye. Beyond that small squares appear; at 0.5 they are plain, and at 1 whole blocks show, in a file that looks perfect until somebody edits it. So keep what you may still edit at 0.1 or below, and use the higher steps for copies. More places like these, at every distance and beside a JPEG: [what each distance does, in pictures](distances.md).

## The sizes

Under the list you see the size of the original, the size of the result, and, with several photos, an estimate for all of them. The estimate comes from small samples of up to six photos.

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
| 0, 1, 2, 4 | The whole photo, 100%, 200%, 400% |
| W, Shift+W | The next worst part, the one before |
| [ and ] | One step of distance down, up |
| M | Mark an area; Esc cancels |
| P | +2 stops, Shadows, both, none |
| G | The folder, and back |
| B | Try it blind |
| Ctrl+Left, Ctrl+Right | The photo before, the next one |

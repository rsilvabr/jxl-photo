"""Draws the program's icon (gui/icon.ico): a loupe over a photo, cut down the
middle, the original on the left and the result on the right."""
from pathlib import Path

from PIL import Image, ImageDraw

SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def draw(n):
    k = 8
    s = n * k
    im = Image.new("RGBA", (s, s))
    d = ImageDraw.Draw(im)
    small = n <= 24
    d.rounded_rectangle((0, 0, s - 1, s - 1), s * 0.2, fill="#1d1d1d")
    m = s * (0.12 if small else 0.15)
    box = (m, m, s - m, s - m)
    d.pieslice(box, 90, 270, fill="#e9e9e9")
    d.pieslice(box, 270, 90, fill="#efa53a")
    if not small:                                   # the photo inside: a ridge, both sides
        lens = Image.new("L", (s, s))
        ImageDraw.Draw(lens).ellipse(box, fill=255)
        ridge = Image.new("L", (s, s))
        pts = [(0, .70), (.30, .47), (.42, .57), (.60, .37), (.86, .66), (1, .62), (1, 1), (0, 1)]
        ImageDraw.Draw(ridge).polygon([(x * s, y * s) for x, y in pts], fill=255)
        for colour, x0, x1 in (("#8f8f8f", 0, .5), ("#a5640c", .5, 1)):
            half = Image.new("L", (s, s))
            half.paste(ridge.crop((int(x0 * s), 0, int(x1 * s), s)), (int(x0 * s), 0))
            im.paste(colour, (0, 0), Image.composite(half, Image.new("L", (s, s)), lens))
    w = max(k * (2 if small else 1), s * 0.035)
    ImageDraw.Draw(im).rectangle((s / 2 - w / 2, m * .5, s / 2 + w / 2, s - m * .5), fill="#1d1d1d")
    return im.resize((n, n), Image.LANCZOS)


if __name__ == "__main__":
    ims = [draw(n) for n in SIZES]
    out = Path(__file__).resolve().parent.parent / "icon.ico"
    ims[-1].save(out, sizes=[(n, n) for n in SIZES], append_images=ims[:-1])
    draw(256).save(out.parent / "web" / "icon.png")
    print(out)

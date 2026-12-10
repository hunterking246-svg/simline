"""Draw the app icons (run by the workflow, so no image files need to be stored in the repository)."""
import glob, math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "site" / "icons"
TURF, LIME, WHITE = (14, 58, 44), (212, 242, 90), (242, 247, 239)
fonts = sorted(f for f in glob.glob("/usr/share/fonts/**/*.ttf", recursive=True) if "Bold" in f and ("DejaVuSans" in f or "Liberation" in f))
FONT = fonts[0] if fonts else None

def icon(size, pad, name):
    im = Image.new("RGBA", (size, size), TURF + (255,)); d = ImageDraw.Draw(im)
    s = size * (1 - 2 * pad); x0 = y0 = (size - s) / 2; n = 9; bw = s / n
    for i in range(n):
        h = s * 0.62 * math.exp(-((i - 4) / 2.2) ** 2) + s * 0.06
        d.rounded_rectangle([x0 + i * bw + bw * .12, y0 + s * .78 - h, x0 + (i + 1) * bw - bw * .12, y0 + s * .78],
                            radius=max(1, int(bw * .18)), fill=LIME if i < 4 else WHITE)
    d.rectangle([x0 + 4.5 * bw - s * .012, y0 + s * .05, x0 + 4.5 * bw + s * .012, y0 + s * .80], fill=TURF)
    if FONT:
        f = ImageFont.truetype(FONT, int(s * .15)); w = d.textlength("SimLine", font=f)
        d.text(((size - w) / 2, y0 + s * .83), "SimLine", font=f, fill=WHITE)
    OUT.mkdir(parents=True, exist_ok=True); im.save(OUT / name)

icon(192, .10, "icon-192.png"); icon(512, .10, "icon-512.png"); icon(512, .20, "maskable-512.png"); icon(180, .10, "apple-touch-icon.png")
print("icons drawn")

# Usage: uv run --with pillow python tools/make_logo.py wine_cellar   (macOS: uses the Georgia font)
# Draws icon.png (128x128) and logo.png (250x100) for the Home Assistant app store, in the app's
# look: the header's wine glass (24-unit SVG path) in cream on wine red. Drawn large, scaled down.
import math, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(sys.argv[1])
WINE = (123, 30, 58)        # --wine
CREAM = (247, 243, 239)     # --bg
LIGHT_WINE = (208, 96, 127) # dark-mode --wine, reads well on wine red

def glass(draw, ox, oy, u, stroke, line=CREAM, fill=LIGHT_WINE):
    """The app's glass: M7 3h10l-.6 6.2a4.4 4.4 0 0 1-8.8 0L7 3Zm5 11v5m-3.5 2h7 (24 units)."""
    P = lambda x, y: (ox + x * u, oy + y * u)
    arc = [P(12 + 4.4 * math.cos(a), 9.2 + 4.4 * math.sin(a))
           for a in [math.radians(d) for d in range(0, 181, 6)]]
    level = 6.6
    side = lambda y, left: (7 + 0.6 * (y - 3) / 6.2) if left else (17 - 0.6 * (y - 3) / 6.2)
    draw.polygon([P(side(level, True), level), P(side(level, False), level), P(16.4, 9.2)] + arc + [P(7.6, 9.2)], fill=fill)
    bowl = [P(7, 3), P(17, 3), P(16.4, 9.2)] + arc + [P(7.6, 9.2), P(7, 3), P(17, 3)]
    draw.line(bowl, fill=line, width=stroke, joint="curve")
    for a, b in ((P(12, 13.8), P(12, 19)), (P(8.5, 21), P(15.5, 21))):
        draw.line([a, b], fill=line, width=stroke)
        for p in (a, b):
            draw.ellipse((p[0] - stroke / 2, p[1] - stroke / 2, p[0] + stroke / 2, p[1] + stroke / 2), fill=line)

def icon(size):
    big = size * 8
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, big - 1, big - 1), radius=big * 0.22, fill=WINE)
    u = big / 24 * 0.78
    glass(d, (big - 24 * u) / 2, (big - 24 * u) / 2 + big * 0.01, u, int(1.7 * u))
    return img.resize((size, size), Image.LANCZOS)

icon(128).save(OUT / "icon.png", optimize=True)

# Logo: icon + name, transparent background.
W, H, k = 250, 100, 8
logo = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
logo.alpha_composite(icon(80 * k // 8).resize((80 * k, 80 * k), Image.LANCZOS), (6 * k, 10 * k))
d = ImageDraw.Draw(logo)
title = ImageFont.truetype("/System/Library/Fonts/Supplemental/Georgia Bold.ttf", 27 * k)
sub = ImageFont.truetype("/System/Library/Fonts/Supplemental/Georgia.ttf", 15 * k)
d.text((96 * k, 24 * k), "Weinkeller", font=title, fill=(200, 70, 104))  # readable on light and dark
d.text((97 * k, 60 * k), "Wine Cellar", font=sub, fill=(140, 128, 133))
logo.resize((W, H), Image.LANCZOS).save(OUT / "logo.png", optimize=True)
print("ok")

#!/usr/bin/env python3
"""Regenerate src/hud-card.png from src/background.png.

background.png is a 16:9 kiosk frame, far too wide (and far too large - 8001x4501,
~137 MB once decoded) to hand to a phone. The mobile layout only needs the top of
the left sidebar: the "amadeus APAC" wordmark and the PASSENGER BOARDED panel.
This crops exactly that region and fades the two cut edges so the card blends into
the page gradient.

Run this after editing background.png:

    python3 tools/make-hud-card.py

The crop bounds below are also baked into style.css (.hud-card aspect ratio and the
.pb overlay box). If you change them here, update the values noted in style.css too.
"""

import os

from PIL import Image

# Crop window, as a fraction of background.png.
# Left/top edges land on the frame's own border, so they are left hard.
# Right edge stops just inside the sidebar; bottom edge cuts below the tick bar.
X0, X1 = 0.000, 0.299
Y0, Y1 = 0.025, 0.385

FADE_RIGHT = 0.035  # fraction of the crop width faded out at the right edge
FADE_BOTTOM = 0.070  # fraction of the crop height faded out at the bottom edge
OUT_WIDTH = 1400  # enough for a 460 px phone at 3x

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src", "background.png")
DST = os.path.join(ROOT, "src", "hud-card.png")


def main():
    src = Image.open(SRC).convert("RGBA")
    w, h = src.size
    crop = src.crop((round(X0 * w), round(Y0 * h), round(X1 * w), round(Y1 * h)))
    cw, ch = crop.size

    alpha = crop.split()[-1].load()
    fade_x = max(1, round(cw * FADE_RIGHT))
    fade_y = max(1, round(ch * FADE_BOTTOM))
    for x in range(cw - fade_x, cw):
        k = (cw - x) / fade_x
        for y in range(ch):
            alpha[x, y] = round(alpha[x, y] * k)
    for y in range(ch - fade_y, ch):
        k = (ch - y) / fade_y
        for x in range(cw):
            alpha[x, y] = round(alpha[x, y] * k)

    out = crop.resize((OUT_WIDTH, round(OUT_WIDTH * ch / cw)), Image.LANCZOS)
    out.save(DST, optimize=True)
    print("wrote %s  %dx%d  aspect %.4f" % (DST, out.size[0], out.size[1], out.size[0] / out.size[1]))


if __name__ == "__main__":
    main()

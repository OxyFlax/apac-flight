# Apac Flight

Simple web page displaying the flights in APAC area.

## Layout

The page has two layouts, picked by a single media query in `src/style.css`:

| | when | looks like |
|---|---|---|
| **HUD** | `min-width: 620px` and `min-aspect-ratio: 13/10` | the original 16:9 kiosk frame, `src/background.png` stretched full-bleed with the map showing through its window |
| **Stacked** | anything else (phones, portrait tablets, small windows) | the sidebar panel as a card on top, map filling the rest |

`src/background.png` is 8001x4501 (~137 MB decoded), so the stacked layout does not
use it at all - its `background-image` is declared *inside* the HUD media query,
which is what stops phones from downloading it. The card instead uses
`src/hud-card.png`, a crop of the same artwork's sidebar panel.

`index.html` reads the `--hud` custom property to decide the map's zoom and icon
size, so the layout is defined in exactly one place.

## Regenerating `src/hud-card.png`

`hud-card.png` is derived from `background.png`. After editing the artwork:

```sh
python3 tools/make-hud-card.py     # needs Pillow
```

The crop window lives at the top of that script. The `.hud-card` aspect ratio and
the `.pb` counter box in `src/style.css` are derived from it - if you change the
crop, update the values flagged "crop-derived" there too.

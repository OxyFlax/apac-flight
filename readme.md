# Apac Flight

Simple web page displaying the flights in APAC area.

## Layout

The page has two layouts, picked by a single media query in `src/style.css`:

| | when | looks like |
|---|---|---|
| **HUD** | `min-width: 620px` and `min-aspect-ratio: 13/10` | the kiosk frame: rail on the left, map filling the notched window |
| **Stacked** | anything else (phones, portrait tablets, small windows) | the rail as a card on top, map filling the rest |

Both are built from the same pieces - rail, panel, map window - so the artwork is
never cropped or squashed to fit; only the arrangement changes.

## One unit

Everything in HUD mode is sized in `--u`, one **hud unit** = 1% of the original
artwork's width:

```css
--u: min(1vw, 1.7776vh);
```

It tracks the window's width until the window stops being 16:9, and is capped by
its height after that. Every measurement in the stylesheet is a multiple of it,
read straight off `src/background.png` - the rail runs `2.61 -> 29.98` across,
the window takes the rest. That has two consequences:

- at 16:9 the page **is** the original artwork, to within a fraction of a pixel;
- at any other shape nothing is scaled unevenly, so nothing can distort. Extra
  width widens the map, extra height lengthens the rail's connector line.

## Artwork

The line art is SVG, traced from `src/background.png` by `tools/trace-artwork.py`:

| file | what |
|---|---|
| `src/logo.svg` | the "amadeus APAC" wordmark |
| `src/panel.svg` | the PASSENGER BOARDED panel, roundel and tick bars |
| `src/compass.svg` | the aircraft compass (HUD only - its `background-image` is declared *inside* the media query, which is what stops phones from downloading it) |

Their viewBoxes are in hud units too, so a box measured by the tool can be pasted
straight into the stylesheet. Everything else - the chamfers, the notches, the
corner brackets, the tick comb, the grid - is CSS.

`src/background.png` is the source artwork and is **no longer served to the
browser**; it is 8001x4501, and stretching it to a window that was not 16:9 was
what squashed the compass into an ellipse. The three SVGs together are 58 kB
against its 552 kB.

## Regenerating the SVGs

After editing `src/background.png`:

```sh
python3 tools/trace-artwork.py     # needs Pillow + numpy
```

The tool prints each file's viewBox. If a region moves, the matching numbers in
`src/style.css` need the same edit - the crop windows live at the top of the
script, and the counter's slot inside `.panel` is a fraction of `panel.svg`'s
own viewBox.

## Counter

`index.html` reads the `--hud` custom property to decide the map's zoom and icon
size, so the layout is defined in exactly one place. The passenger count is
driven by `pb_year` at the top of the script.
